"""Build metadata, publish verified Windows assets, and resume Discord delivery."""

import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from voice import highlights, render

REPO = os.environ["GITHUB_REPOSITORY"]
WEB = f"https://github.com/{REPO}"
EXE = Path("dist/Kyouka.exe")
MARKER = re.compile(r"<!-- kyouka-v1:([A-Za-z0-9+/=]+) -->")
VERSION = re.compile(r'^__version__ = "(\d+)\.(\d+)\.(\d+)"$', re.M)


def run(*args):
    return subprocess.check_output(args, encoding="utf-8").strip()


def api(path, *, method='PATCH', **data):
    cmd = ["gh", "api", f"repos/{REPO}/{path}"]
    if data:
        cmd += ["--method", method, "--input", "-"]
    return json.loads(subprocess.check_output(cmd, input=json.dumps(data).encode() if data else None))


def version(ref):
    match = VERSION.search(run("git", "show", f"{ref}:src/__init__.py"))
    if not match:
        raise ValueError("Missing application version")
    return tuple(map(int, match.groups()))


def revision():
    sha = run("git", "rev-parse", "HEAD")
    if sha != os.environ["GITHUB_SHA"]:
        raise ValueError("Checkout differs from the validated commit")
    base = run("git", "rev-parse", "HEAD^1")
    old, new = version(base), version(sha)
    if not ((old[:2] == (1, 0) and new == (1, 1, 0))
            or (old[:2] == (1, 1) and new == (1, 1, old[2] + 1))):
        raise ValueError(f"Unexpected version transition {old} -> {new}")
    return sha, base, "v" + ".".join(map(str, new))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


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
    page = f"{WEB}/releases/tag/{tag}"
    download = f"{WEB}/releases/download/{tag}/{EXE.name}"
    compare = f"{WEB}/compare/{base}...{tag}"
    text = render(tag, context, items, prior, page, download, compare)
    return dict(sha=sha, base=base, tag=tag, context=context, text=text,
                source=pr["html_url"] if pr else f"{WEB}/commit/{sha}",
                size=EXE.stat().st_size, digest=digest(EXE), status="pending")


def verify_asset(release, state):
    assets = release["assets"]
    if len(assets) != 1 or assets[0]["name"] != EXE.name or assets[0]["size"] != state["size"]:
        raise ValueError("Unexpected release assets")
    destination = EXE.with_suffix(".download")
    destination.parent.mkdir(exist_ok=True)
    with destination.open("wb") as stream:
        subprocess.run(["gh", "api", f"repos/{REPO}/releases/assets/{assets[0]['id']}",
                        "-H", "Accept: application/octet-stream"], stdout=stream, check=True)
    # Draft URLs use a temporary untagged slug. The API asset ID is stable.
    expected_url = f"{WEB}/releases/download/{state['tag']}/{EXE.name}"
    if not release["draft"] and assets[0]["browser_download_url"] != expected_url:
        raise ValueError("Unexpected public download URL")
    if digest(destination) != state["digest"]:
        raise ValueError("Downloaded EXE checksum mismatch")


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
            upload = f"/repos/{REPO}/{endpoint}/assets?name={EXE.name}"
            headers = {"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                       "User-Agent": "Kyouka-Release/1.1", "Content-Length": str(state["size"]),
                       "Content-Type": "application/octet-stream"}
            conn = http.client.HTTPSConnection("uploads.github.com", timeout=120)
            try:
                with EXE.open("rb") as stream:
                    conn.request("POST", upload, stream, headers)
                response = conn.getresponse()
                if response.status != 201:
                    raise RuntimeError(f"EXE upload failed (HTTP {response.status})")
            finally:
                conn.close()
            current = api(endpoint)
        verify_asset(current, state)
        current = api(endpoint, draft=False, make_latest="false" if newer else "legacy")
    if current["draft"] or api(f"git/ref/tags/{tag}")["object"]["sha"] != sha:
        raise ValueError("Published tag not verified")
    verify_asset(current, state)
    print(current["html_url"], state["digest"])


def send(text, before_send):
    url = urlsplit(os.environ.get("KYOUKA_DISCORD_WEBHOOK", "").strip())
    if url.hostname not in {"discord.com", "discordapp.com", "ptb.discord.com", "canary.discord.com"} \
            or url.scheme != "https" or not re.fullmatch(r"/api/(?:v\d+/)?webhooks/\d+/[\w.-]+", url.path):
        raise ValueError("Missing or invalid Discord webhook")
    payload = {"username": "Kyouka", "content": text, "allowed_mentions": {"parse": []},
               "avatar_url": f"https://raw.githubusercontent.com/{REPO}/main/assets/icons/caravan_buddy_icon_103601.png"}
    before_send()
    conn = http.client.HTTPSConnection(url.hostname, timeout=25)
    try:
        conn.request("POST", url.path + "?wait=true", json.dumps(payload).encode(),
                     {"Content-Type": "application/json", "User-Agent": "Kyouka-Release/1.1"})
        response = conn.getresponse()
        if 400 <= response.status < 500:
            return None
        if response.status != 200:
            raise RuntimeError("Uncertain Discord response")
        message = json.loads(response.read())["id"]
        if not re.fullmatch(r"\d{15,22}", message):
            raise ValueError("Invalid receipt")
        return message
    except Exception:
        raise RuntimeError("Delivery uncertain. Check Discord before resuming.") from None
    finally:
        conn.close()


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
    if not state["text"].endswith(f"Compare](<{WEB}/compare/{state['base']}...{state['tag']}>)"):
        raise ValueError("Unexpected comparison target")
    message = send(state["text"], lambda: record("sending"))
    if not message:
        record("pending")
        raise RuntimeError("Discord rejected the post. Fix the webhook before retrying.")
    record("sent", message)
    print("Discord message", message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["preview", "publish", "announce"])
    action = parser.parse_args().action
    sha, base, tag = revision()
    if action != "preview" and (os.environ["GITHUB_REF"] != "refs/heads/main"
                                or os.environ["GITHUB_EVENT_NAME"] not in {"push", "workflow_dispatch"}):
        raise ValueError("Publication requires main")
    recovery = os.getenv("RECOVER_TAG", "")
    if recovery:
        if (action != "announce" or os.environ["GITHUB_EVENT_NAME"] != "workflow_dispatch"
                or not re.fullmatch(r"v1\.1\.\d+", recovery)):
            raise ValueError("Recovery requires a published v1.1.x tag")
        tag = recovery
        sha = api(f"git/ref/tags/{tag}")["object"]["sha"]
        run("git", "merge-base", "--is-ancestor", sha, "HEAD")
        base = run("git", "rev-parse", sha + "^1")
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
