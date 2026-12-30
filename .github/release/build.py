"""Build the single console-capable Windows executable and check its entry point."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

from release import EXE, revision


def main():
    _, _, tag = revision()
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
    with tempfile.TemporaryDirectory(prefix="Kyouka portable ") as other:
        env = dict(os.environ, PYTHONUTF8="1")
        for args in (["--app-version"], ["--help"]):
            result = subprocess.run([str(EXE.resolve()), *args], cwd=other, env=env,
                                    capture_output=True, encoding="utf8", timeout=120, check=True)
            expected = tag if args == ["--app-version"] else "--cli"
            if expected not in result.stdout:
                raise RuntimeError(f"Unexpected output for {args}")
        if not (EXE.parent / "KyoukaData").is_dir() or list(Path(other).iterdir()):
            raise RuntimeError("Portable data was not isolated beside the application")


if __name__ == "__main__":
    main()
