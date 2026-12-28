#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
priconne_asset_extractor.py
===========================
Main entry point for Kyouka Asset Explorer Beta.

- Default (no flags): launches the Desktop GUI (falls back to interactive CLI
  automatically if a display / Tkinter is unavailable).
- `--cli`: opens the interactive terminal menu.
- `--manifest ...`, `--retry-failed`, `--explain ...`: runs non-interactive CLI.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path


def _read_application_version_fallback() -> str:
    try:
        init_text = (Path(__file__).resolve().parent / "src" / "__init__.py").read_text(
            encoding="utf-8"
        )
        match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', init_text)
        if match:
            return match.group(1)
    except OSError:
        pass
    return "unknown"


def _has_flag(args: Sequence[str], flag: str) -> bool:
    prefix = f"{flag}="
    return any(item == flag or item.startswith(prefix) for item in args)


def _flag_value(args: Sequence[str], flag: str) -> str:
    prefix = f"{flag}="
    for idx, item in enumerate(args):
        if item == flag and idx + 1 < len(args):
            return str(args[idx + 1])
        if item.startswith(prefix):
            return item[len(prefix) :]
    return ""


def _has_bundle_name_option(args: Sequence[str]) -> bool:
    return any(_has_flag(args, flag) for flag in (
        "--normalize-bundle-names", "--revert-bundle-names", "--bundle-family", "--batch-id", "--apply",
    ))


def _has_unit_export_option(args: Sequence[str]) -> bool:
    return any(_has_flag(args, flag) for flag in (
        "--export-unit-jsonl", "--db", "--overwrite",
    ))


def _ensure_requests(args: Sequence[str] = ()) -> None:
    if importlib.util.find_spec("requests") is None:
        missing_msg = (
            "The 'requests' package is not installed. "
            "Run: python -m pip install -r requirements.txt"
        )
        has_json = "--json" in args
        atlas_op = next(
            (op for op in ("slice", "compare", "rebuild") if _has_flag(args, f"--atlas-{op}")),
            None,
        )
        if has_json and (
            atlas_op is not None
            or _has_bundle_name_option(args)
            or _has_unit_export_option(args)
            or "--update-master-db" in args
            or "--list-bundles" in args
            or _has_flag(args, "--manifest")
        ):
            if hasattr(sys.stdout, "reconfigure"):
                try:
                    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
                except Exception:  # noqa: BLE001, S110
                    pass
            app_ver = _read_application_version_fallback()
            if atlas_op is not None:
                payload: dict[str, object] = {
                    "operation": atlas_op,
                    "outcome": "error",
                    "counts": {},
                    "details": [],
                    "diagnostics": [missing_msg],
                }
            elif _has_bundle_name_option(args):
                undo = _has_flag(args, "--revert-bundle-names")
                payload = {
                    "schema_version": 1,
                    "application_version": app_ver,
                    "command": "revert_bundle_names" if undo else "normalize_bundle_names",
                    "dry_run": not _has_flag(args, "--apply"),
                    "outcome": "error",
                    "root": _flag_value(args, "--revert-bundle-names" if undo else "--normalize-bundle-names"),
                    "mode": "revert" if undo else (_flag_value(args, "--bundle-family") or "auto"),
                    "batch_id": _flag_value(args, "--batch-id") or None,
                    "journal_path": None,
                    "counts": {},
                    "items": [],
                    "warnings": [],
                    "error": missing_msg,
                }
            elif _has_unit_export_option(args):
                raw_uid = _flag_value(args, "--export-unit-jsonl").strip()
                parsed_uid = (
                    int(raw_uid) if raw_uid.isascii() and raw_uid.isdigit() else None
                )
                payload = {
                    "schema_version": 1,
                    "application_version": app_ver,
                    "command": "export_unit_jsonl",
                    "status": "error",
                    "unit_id": parsed_uid,
                    "unit_name": "",
                    "db_path": _flag_value(args, "--db"),
                    "truth_version": None,
                    "output_path": _flag_value(args, "--output"),
                    "entry_count": 0,
                    "tables_matched": [],
                    "warnings": [],
                    "error": missing_msg,
                }
            elif "--update-master-db" in args:
                payload = {
                    "schema_version": 1,
                    "application_version": app_ver,
                    "status": "error",
                    "updated": False,
                    "provider": "official_cdb",
                    "db_path": "",
                    "previous_truth_version": None,
                    "truth_version": None,
                    "previous_sha256": None,
                    "sha256": None,
                    "adapter_schema_version": None,
                    "adapter_contract_sha256": None,
                    "table_count": None,
                    "rsa_signature_status": None,
                    "aes_gcm_status": None,
                    "warnings": [],
                    "error": missing_msg,
                }
            elif "--list-bundles" in args:
                payload = {
                    "schema_version": 1,
                    "application_version": app_ver,
                    "command": "list_bundles",
                    "status": "error",
                    "truth_version": _flag_value(args, "--version") or None,
                    "manifest_filter": _flag_value(args, "--manifest"),
                    "manifests_matched": [],
                    "complete": False,
                    "count": 0,
                    "entries": [],
                    "warnings": [],
                    "error": {
                        "stage": "request",
                        "cause_code": "bad_request",
                        "retryable": False,
                        "message": missing_msg,
                    },
                }
            else:
                payload = {
                    "schema_version": 1,
                    "application_version": app_ver,
                    "command": "sync_bundles",
                    "status": "error",
                    "truth_version": _flag_value(args, "--version") or None,
                    "manifest_filter": _flag_value(args, "--manifest"),
                    "manifests_matched": [],
                    "output_dir": _flag_value(args, "--output"),
                    "effective_settings": {},
                    "match_count": 0,
                    "complete": False,
                    "summary": {
                        "matched": 0,
                        "downloaded": 0,
                        "reused": 0,
                        "converted": 0,
                        "skipped": 0,
                        "failed_downloads": 0,
                        "failed_conversions": 0,
                    },
                    "results": [],
                    "warnings": [],
                    "error": {
                        "stage": "request",
                        "cause_code": "bad_request",
                        "retryable": False,
                        "message": missing_msg,
                    },
                }
            print(json.dumps(payload, ensure_ascii=False))
            sys.exit(1)
        print(
            "[ERROR] The 'requests' package is not installed.\n"
            "Run the following command first:\n"
            "  python -m pip install -r requirements.txt\n"
            "Or double-click 'run_gui.bat' on Windows.",
            file=sys.stderr,
        )
        sys.exit(1)


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    _ensure_requests(args)

    has_headless_op = (
        any(item.startswith(("--atlas-", "--restore-canvas")) for item in args)
        or _has_bundle_name_option(args)
        or _has_unit_export_option(args)
        or "--update-master-db" in args
        or "--list-bundles" in args
        or ("--json" in args and _has_flag(args, "--manifest"))
    )

    # Explicit GUI flag or zero arguments -> launch Desktop GUI with CLI fallback
    if not args or ("--gui" in args and not has_headless_op):
        try:
            import tkinter as tk

            from src.gui import launch_gui

            launch_gui()
            return
        except Exception as exc:
            if "--gui" in args:
                print(f"[ERROR] Unable to open the GUI: {exc}", file=sys.stderr)
                sys.exit(1)
            if not isinstance(exc, ImportError) and not (
                isinstance(exc, (tk.TclError, RuntimeError))
                and any(marker in str(exc).casefold() for marker in (
                    "no display", "couldn't connect to display", "cannot open display",
                    "display name", "missing display", "headless", "init.tcl", "tk.tcl",
                ))
            ):
                raise
            print(
                f"[INFO] GUI is unavailable ({exc}). Falling back to the interactive CLI...\n"
            )
            from src.cli import run_interactive

            run_interactive()
            return

    if "--cli" in args and not has_headless_op:
        args = [a for a in args if a != "--cli"]

    from src.cli import main as cli_main

    cli_main(args)


if __name__ == "__main__":
    main()
