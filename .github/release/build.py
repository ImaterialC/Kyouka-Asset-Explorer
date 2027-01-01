"""Build the single console-capable Windows executable and check its entry point."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from release import EXE, VERSION, revision


def build_tag() -> str:
    if "GITHUB_SHA" in os.environ:
        return revision()[2]
    match = VERSION.search(Path("src/__init__.py").read_text(encoding="utf8"))
    if not match:
        raise ValueError("Missing application version")
    return "v" + ".".join(match.groups())


def smoke_test(tag: str) -> None:
    with tempfile.TemporaryDirectory(prefix="Kyouka portable ") as other:
        def probe(*args: str, expected_code: int = 0) -> str:
            result = subprocess.run(
                [str(EXE.resolve()), *args], cwd=other, env=dict(os.environ, PYTHONUTF8="1"),
                capture_output=True, encoding="utf8", timeout=120, check=False,
            )
            if result.returncode != expected_code:
                raise RuntimeError(f"{args} exited with {result.returncode}: {result.stderr[-500:]}")
            return result.stdout

        if tag not in probe("--app-version") or "--cli" not in probe("--help"):
            raise RuntimeError("Unexpected version or help output")
        # Only the packaged catalog has 'chirps'. The fallback also knows 'guildhouse'.
        for alias in ("guildhouse", "chirps"):
            resolution = json.loads(probe("--resolve-alias", alias))
            if "room_unit_comments" not in resolution["suggested_tables"]:
                raise RuntimeError(f"Missing packaged alias: {alias}")

        # Reach AES-GCM with a complete 316-byte header and four payload bytes.
        # Only the expected authentication failure proves the frozen backend ran.
        with tempfile.TemporaryDirectory(prefix="Kyouka probe ") as probe_dir:
            dummy = Path(probe_dir) / "probe.cdb"
            dummy.write_bytes(b"\xda\x7a\x00\x03" + bytes(316))
            summary = probe("--inspect-cdb", str(dummy), "--cdb-skip-signature", expected_code=1)
            if "aes_gcm_decrypt: AES-GCM authentication failed" not in summary:
                raise RuntimeError(f"Frozen cryptography probe failed: {summary[-1000:]}")

        if not (EXE.parent / "KyoukaData").is_dir() or list(Path(other).iterdir()):
            raise RuntimeError("Portable data was not isolated beside the application")


def main():
    tag = build_tag()
    # Preserve inherited console handles for cmd, PowerShell, pipes and redirection.
    # Hide only the console owned by the bootloader on Explorer launch.
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onefile", "--console", "--hide-console", "hide-early",
        "--name", EXE.stem, "--icon", "assets/kyouka.ico",
        "--add-data", "assets:assets", "--add-data", "config:config",
        "--add-data", "src/__init__.py:src", "--collect-all", "UnityPy",
        "kyouka_asset_explorer.py",
    ], check=True)
    smoke_test(tag)


if __name__ == "__main__":
    main()
