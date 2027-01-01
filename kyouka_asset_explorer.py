#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Primary command-line entry point for Kyouka Asset Explorer.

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


def _configure_console_streams(*, force_utf8: bool = False) -> None:
    """Configure stdout/stderr safely for Windows CP932 TTYs and piped/JSON runs."""
    for stream in (sys.stdout, sys.stderr):
        if stream is None:
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue
        try:
            is_tty = bool(stream.isatty())
        except (AttributeError, ValueError, OSError):
            is_tty = False
        try:
            if force_utf8 or not is_tty:
                reconfigure(encoding="utf-8", errors="replace")
            else:
                reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    _configure_console_streams(force_utf8="--json" in args)
    from priconne_asset_extractor import main as launch
    launch(args)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    _configure_console_streams(force_utf8="--json" in sys.argv[1:])
    if getattr(sys, "frozen", False):
        prepare_portable_data()
    main()
