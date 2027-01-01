"""Build metadata, publish verified Windows assets, and resume Discord delivery."""

import argparse
import base64
from collections.abc import Sequence
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit

from voice import highlights, render

REPO = os.environ.get("GITHUB_REPOSITORY", "").strip()
WEB = f"https://github.com/{REPO}" if REPO else ""
EXE = Path("dist/Kyouka.exe")
MARKER = re.compile(r"<!-- kyouka-v1:([A-Za-z0-9+/=]+) -->")
VERSION = re.compile(r'^__version__ = "(\d+)\.(\d+)\.(\d+)"$', re.M)


def _repo() -> str:
    repo = REPO or os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not repo:
        raise ValueError("Missing GITHUB_REPOSITORY")
    return repo


def _web() -> str:
    return WEB or f"https://github.com/{_repo()}"


def run(*args):
    return subprocess.check_output(args, encoding="utf-8").strip()


def api(path, *, method='PATCH', **data):
    cmd = ["gh", "api", f"repos/{_repo()}/{path}"]
    if data:
        cmd += ["--method", method, "--input", "-"]
    return json.loads(subprocess.check_output(cmd, input=json.dumps(data).encode() if data else None))


def version(ref):
    match = VERSION.search(run("git", "show", f"{ref}:src/__init__.py"))
    if not match:
        raise ValueError("Missing application version")
    return tuple(map(int, match.groups()))


def is_docs_only_change(files: Sequence[str]) -> bool:
    for raw in files:
        path = raw.strip().replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]
        path = path.lstrip("/")
        if (path.startswith(("src/", "assets/", "config/", "tests/", "run_",
                             ".github/workflows/", ".github/release/"))
                or path.lower().endswith(".py") or path == "requirements.txt"):
            return False
        if not (path.lower().endswith(".md")
                or path.startswith(("docs/", "Reviews/", "Kyouka-Asset-Explorer/Reviews/"))
                or path in {"LICENSE", ".github/FUNDING.yml"}):
            return False
    return bool(files)


def _release_tag(old, new):
    if not ((old[:2] == (1, 0) and new == (1, 1, 0))
            or (old[:2] == (1, 1) and new == (1, 1, old[2] + 1))):
        raise ValueError(f"Unexpected version transition {old} -> {new}")
    return "v" + ".".join(map(str, new))


def _checkout_sha(*, required: bool = True) -> str:
    sha = run("git", "rev-parse", "HEAD")
    expected = os.environ.get("GITHUB_SHA")
    if (required or expected is not None) and sha != expected:
        raise ValueError("Checkout differs from the validated commit")
    return sha


def evaluate_release_gate(base_ref: str | None = None) -> tuple[bool, str, str]:
    sha = _checkout_sha(required=False)
    base = (base_ref or "").strip()
    if not base or base == "0" * 40:
        base = run("git", "rev-parse", "HEAD^1")
    old, new = version(base), version(sha)
    if old == new:
        names = run("git", "-c", "core.quotepath=false", "diff", "--no-renames",
                    "--name-only", "-z", base, sha, "--")
        if is_docs_only_change(names.rstrip("\0").split("\0")):
            return False, "", "docs-only change; skipping Windows EXE build and release"
        raise ValueError(f"Non-documentation changes require a version bump in src/__init__.py (still {old})")
    tag = _release_tag(old, new)
    return True, tag, f"release required for {tag}"


def revision():
    sha = _checkout_sha()
    # Recovery reconstructs this exact first-parent identity from the tag.
    base = run("git", "rev-parse", "HEAD^1")
    return sha, base, _release_tag(version(base), version(sha))


def digest(path):
    with path.open("rb") as stream:
        if hasattr(hashlib, "file_digest"):
            return hashlib.file_digest(stream, "sha256").hexdigest()
        checksum = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
        return checksum.hexdigest()


def unpack(release):
    match = MARKER.search(release["body"] or "")
    if not match:
        raise ValueError("Unmanaged release. Inspect it without overwriting.")
    return json.loads(base64.b64decode(match[1], validate=True))


def pack(state):
    value = base64.b64encode(json.dumps(state, ensure_ascii=False).encode()).decode()
    return f"<!-- kyouka-v1:{value} -->"


def history(tag):
    prior = []
    newest = False
    current = None
    page = 1
    patch = int(tag.split(".")[-1])
    while True:
        batch = api(f"releases?per_page=100&page={page}")
        for release in batch:
            name = release["tag_name"]
            if name == tag:
                if current:
                    raise ValueError("Duplicate release")
                current = release
            elif re.fullmatch(r"v1\.1\.\d+", name) and not release["draft"]:
                number = int(name.split(".")[-1])
                if number > patch:
                    newest = True
                elif patch - 3 <= number < patch and MARKER.search(release["body"] or ""):
                    prior.append(unpack(release)["text"].splitlines()[0])
        if len(batch) < 100:
            return current, prior, newest
        page += 1


def compose(sha, base, tag, prior):
    title = run("git", "log", "-1", "--format=%s", sha)
    body = ""
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf8"))
    pr = event.get("pull_request")
    if not pr:
        try:
            prs = api(f"commits/{sha}/pulls")
        except subprocess.CalledProcessError:
            prs = []
        pr = next((p for p in prs if p.get("merge_commit_sha") == sha and p.get("merged_at")
                   and p["base"]["ref"] == "main"), None)
    if pr:
        title, body = pr["title"], pr["body"] or ""
    files = run("git", "diff", "--name-only", base, sha).splitlines()
    context, items = highlights(title, body, files, tag == "v1.1.0")
    page = f"{_web()}/releases/tag/{tag}"
    download = f"{_web()}/releases/download/{tag}/{EXE.name}"
    compare = f"{_web()}/compare/{base}...{tag}"
    text = render(tag, context, items, prior, page, download, compare)
    return dict(sha=sha, base=base, tag=tag, context=context, text=text,
                source=pr["html_url"] if pr else f"{_web()}/commit/{sha}",
                size=EXE.stat().st_size, digest=digest(EXE), status="pending")


def verify_asset(release, state):
    assets = release["assets"]
    if len(assets) != 1 or assets[0]["name"] != EXE.name or assets[0]["size"] != state["size"]:
        raise ValueError("Unexpected release assets")
    destination = EXE.with_suffix(".download")
    destination.parent.mkdir(exist_ok=True)
    with destination.open("wb") as stream:
        subprocess.run(["gh", "api", f"repos/{_repo()}/releases/assets/{assets[0]['id']}",
                        "-H", "Accept: application/octet-stream"], stdout=stream, check=True)
    # Draft URLs use a temporary untagged slug. The API asset ID is stable.
    expected_url = f"{_web()}/releases/download/{state['tag']}/{EXE.name}"
    if not release["draft"] and assets[0]["browser_download_url"] != expected_url:
        raise ValueError("Unexpected public download URL")
    if digest(destination) != state["digest"]:
        raise ValueError("Downloaded EXE checksum mismatch")


def _upload_exe_asset(endpoint: str, state: dict) -> dict:
    upload = f"/repos/{_repo()}/{endpoint}/assets?name={EXE.name}"
    headers = {"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
               "User-Agent": "Kyouka-Release/1.1", "Content-Length": str(state["size"]),
               "Content-Type": "application/octet-stream"}
    backoff = (0, 2, 6)
    for attempt, delay in enumerate(backoff, start=1):
        if delay:
            time.sleep(delay)
            # A lost response can hide a successful upload. Never overwrite a draft.
            current = api(endpoint)
            if not current["draft"] or current["target_commitish"] != state["sha"]:
                raise ValueError("Draft changed during upload")
            if current["assets"]:
                return current  # verify_asset checks name, size and downloaded bytes
        try:
            with closing(http.client.HTTPSConnection("uploads.github.com", timeout=180)) as conn:
                with EXE.open("rb") as stream:
                    conn.request("POST", upload, stream, headers)
                status = conn.getresponse().status
        except (OSError, http.client.HTTPException):
            if attempt == len(backoff):
                raise
            continue
        if status == 201:
            return api(endpoint)
        if attempt == len(backoff) or not (status == 429 or 500 <= status < 600):
            raise RuntimeError(f"EXE upload failed (HTTP {status})")


def publish(current, state, newer):
    tag, sha = state["tag"], state["sha"]
    ref = f"refs/tags/{tag}"
    existing = run("git", "ls-remote", "origin", ref)
    if existing and (not current or existing.split()[0] != sha):
        raise ValueError("Tag already exists or does not match release commit")
    if not current:
        notes = state["text"].split("\n\n", 1)[1].split("\n\n### ")[0]
        notes += f"\n\n[Changes]({state['source']})\n\nSHA-256: `{state['digest']}`\n\n{pack(state)}"
        # Use the creation response directly. The release list can lag behind.
        current = api("releases", method="POST", tag_name=tag, target_commitish=sha,
                      draft=True, name=f"Kyouka: Asset Explorer — {tag}", body=notes)
        if not current["draft"] or current["tag_name"] != tag:
            raise ValueError("Unexpected draft creation response")
    endpoint = f"releases/{current['id']}"
    if current["draft"]:
        if current["target_commitish"] != sha:
            raise ValueError("Draft targets a different revision")
        if not current["assets"]:
            if digest(EXE) != state["digest"]:
                raise ValueError("Restore the original build artifact for the empty draft")
            current = _upload_exe_asset(endpoint, state)
        verify_asset(current, state)
        current = api(endpoint, draft=False, make_latest="false" if newer else "legacy")
    if current["draft"] or api(f"git/ref/tags/{tag}")["object"]["sha"] != sha:
        raise ValueError("Published tag not verified")
    verify_asset(current, state)
    print(current["html_url"], state["digest"])


def send(text, before_send):
    try:
        url = urlsplit(os.environ.get("KYOUKA_DISCORD_WEBHOOK", "").strip())
    except ValueError:
        raise ValueError("Invalid Discord webhook") from None
    if url.hostname not in {"discord.com", "discordapp.com", "ptb.discord.com", "canary.discord.com"} \
            or url.scheme != "https" or not re.fullmatch(r"/api/(?:v\d+/)?webhooks/\d+/[\w.-]+", url.path):
        raise ValueError("Missing or invalid Discord webhook")
    payload = {"username": "Kyouka", "content": text, "allowed_mentions": {"parse": []},
               "avatar_url": f"https://raw.githubusercontent.com/{_repo()}/main/assets/icons/caravan_buddy_icon_103601.png"}
    before_send()
    for attempt in range(3):
        try:
            with closing(http.client.HTTPSConnection(url.hostname, timeout=25)) as conn:
                conn.request("POST", url.path + "?wait=true", json.dumps(payload).encode(),
                             {"Content-Type": "application/json", "User-Agent": "Kyouka-Release/1.1"})
                response = conn.getresponse()
                status = response.status
                if status == 200:
                    message = json.loads(response.read())["id"]
                    if not re.fullmatch(r"[0-9]{15,22}", message):
                        raise ValueError("Invalid receipt")
                    return message
                if not 400 <= status < 500:
                    raise RuntimeError("Uncertain Discord response")
                if status == 429:
                    delay = _retry_after(response)
        except Exception:  # noqa: BLE001 - conceal remote details at the delivery boundary
            raise RuntimeError("Delivery uncertain. Check Discord before resuming.") from None
        if status != 429:
            # Never echo remote text, even when Discord reflects a token or URL.
            detail = http.client.responses.get(status, "Request rejected")
            raise _DiscordRejectedError(status, detail, retryable=False)
        if attempt == 2:
            raise _DiscordRejectedError(429, f"Rate limited (retry_after={delay:.1f}s)", retryable=True)
        time.sleep(delay)


class _DiscordRejectedError(RuntimeError):
    def __init__(self, status: int, detail: str, retryable: bool):
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail
        self.retryable = retryable


def _retry_after(response) -> float:
    try:
        body_delay = json.loads(response.read(8192)).get("retry_after")
    except (ValueError, AttributeError, OSError, http.client.HTTPException, RecursionError):
        body_delay = None
    for value in (body_delay, response.getheader("Retry-After")):
        try:
            return min(30.0, max(1.0, float(value)))
        except (ValueError, TypeError, OverflowError):
            continue
    return 1.0


def announce(current, state, resolution):
    if not current or current["draft"] or state["status"] == "sent":
        return
    if not os.getenv("KYOUKA_DISCORD_WEBHOOK"):
        raise RuntimeError("Webhook unavailable. Release remains published.")
    endpoint = f"releases/{current['id']}"

    def record(status, message=None):
        state.update(status=status, message=message)
        body = MARKER.sub(pack(state), current["body"], count=1)
        api(endpoint, body=body)

    if state["status"] == "sending":
        if re.fullmatch(r"\d{15,22}", resolution):
            record("sent", resolution)
            return
        if resolution != "confirmed-absent":
            raise RuntimeError("Inspect Discord. Dispatch with the message ID or confirmed-absent.")
    if not state["text"].endswith(f"Compare](<{_web()}/compare/{state['base']}...{state['tag']}>)"):
        raise ValueError("Unexpected comparison target")
    try:
        message = send(state["text"], lambda: record("sending"))
    except _DiscordRejectedError as exc:
        record("pending")
        raise RuntimeError(f"Discord rejected the post (HTTP {exc.status}): {exc.detail}") from None
    record("sent", message)
    print("Discord message", message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["gate", "preview", "publish", "announce"])
    parser.add_argument("--base", default=os.getenv("BASE_SHA"))
    args = parser.parse_args()
    action = args.action
    if action == "gate":
        needed, tag, reason = evaluate_release_gate(args.base)
        print(reason)
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as output:
                print(f"release_needed={str(needed).lower()}", file=output)
                print(f"tag={tag}", file=output)
        return
    if action != "preview" and (os.environ["GITHUB_REF"] != "refs/heads/main"
                                or os.environ["GITHUB_EVENT_NAME"] not in {"push", "workflow_dispatch"}):
        raise ValueError("Publication requires main")
    recovery = os.getenv("RECOVER_TAG", "")
    if recovery:
        if (action != "announce" or os.environ["GITHUB_EVENT_NAME"] != "workflow_dispatch"
                or not re.fullmatch(r"v1\.1\.\d+", recovery)):
            raise ValueError("Recovery requires a published v1.1.x tag")
        _checkout_sha()
        tag = recovery
        sha = api(f"git/ref/tags/{tag}")["object"]["sha"]
        run("git", "merge-base", "--is-ancestor", sha, "HEAD")
        base = run("git", "rev-parse", sha + "^1")
    else:
        sha, base, tag = revision()
    current, prior, newer = history(tag)
    if action == "announce" and not current:
        raise ValueError("Missing release")
    if current:
        state = unpack(current)
        if (state["sha"], state["base"], state["tag"]) != (sha, base, tag):
            raise ValueError("Release identity conflict")
    elif action == "publish":
        state = json.loads(Path("dist/release.json").read_text(encoding="utf8"))
        if (state["sha"], state["base"], state["tag"]) != (sha, base, tag):
            raise ValueError("Build identity conflict")
        if state["digest"] != digest(EXE) or state["size"] != EXE.stat().st_size:
            raise ValueError("Build artifact differs from the Windows build")
    else:
        state = compose(sha, base, tag, prior)
    if action == "preview":
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as output:
            print(f"tag={tag}", file=output)
        Path("dist/preview.txt").write_text(state["text"], encoding="utf8")
        Path("dist/release.json").write_text(json.dumps(state, indent=2), encoding="utf8")
    elif action == "publish":
        publish(current, state, newer)
    else:
        if not current or current["draft"] or api(f"git/ref/tags/{tag}")["object"]["sha"] != sha:
            raise ValueError("Release unavailable")
        verify_asset(current, state)
        announce(current, state, os.getenv("RESOLUTION", ""))


if __name__ == "__main__":
    main()
