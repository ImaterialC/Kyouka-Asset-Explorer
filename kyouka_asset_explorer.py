#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Primary command-line entry point for Kyouka Asset Explorer Beta.

The previous PAE launcher filenames remain available for backward compatibility.
"""
from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path


def prepare_portable_data() -> None:
    import tempfile

    root = Path(sys.executable).resolve().parent / "KyoukaData"
    try:
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryFile(dir=root):
            pass
    except OSError as exc:
        message = (f"Cannot write to {root}. Move the EXE and KyoukaData together "
                   f"to a writable folder.\n{exc}")
        if len(sys.argv) == 1 or "--gui" in sys.argv:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Kyouka", 16)
        else:
            print(message, file=sys.stderr)
        raise SystemExit(1) from exc


def main(argv: list[str] | None = None) -> None:
    from priconne_asset_extractor import main as launch
    launch(argv)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    if getattr(sys, "frozen", False):
        for stream in (sys.stdout, sys.stderr):
            if stream is not None and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        prepare_portable_data()
    main()
