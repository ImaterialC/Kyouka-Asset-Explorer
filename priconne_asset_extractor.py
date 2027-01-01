#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
priconne_asset_extractor.py
===========================
Main entry point for Kyouka Asset Explorer.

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


_VALID_MASTER_DB_PROVIDERS = frozenset({"official_cdb", "robo_ninon", "custom"})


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
    return any(
        _has_flag(args, flag)
        for flag in ("--normalize-bundle-names", "--revert-bundle-names")
    )


def _has_unit_export_option(args: Sequence[str]) -> bool:
    return _has_flag(args, "--export-unit-jsonl")


def _has_strict_island_option(args: Sequence[str]) -> bool:
    return (
        _has_bundle_name_option(args)
        or _has_unit_export_option(args)
        or any(item.startswith(("--atlas-", "--restore-canvas")) for item in args)
    )


def _read_configured_master_db_provider_fallback(args: Sequence[str]) -> str:
    """Resolve configured Master DB provider using stdlib only, or 'unknown'."""
    if "--no-config" in args:
        return "official_cdb"
    candidates: list[Path] = []
    if _has_flag(args, "--config"):
        explicit = _flag_value(args, "--config").strip()
        if not explicit:
            return "unknown"
        candidates.append(Path(explicit).expanduser())
    else:
        frozen = bool(getattr(sys, "frozen", False))
        app_root = (
            Path(sys.executable).resolve().parent / "KyoukaData"
            if frozen
            else Path(__file__).resolve().parent
        )
        candidates.extend((app_root / "kyouka_config.json", app_root / "pae_config.json"))
        if not frozen:
            cwd = Path.cwd()
            if cwd != app_root:
                candidates.extend((cwd / "kyouka_config.json", cwd / "pae_config.json"))

    source = next((candidate for candidate in candidates if candidate.is_file()), None)
    if source is None:
        return "unknown"
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return "unknown"
    if not isinstance(raw, dict):
        return "unknown"
    provider = str(raw.get("master_db_source", "") or "").strip().casefold()
    if provider in _VALID_MASTER_DB_PROVIDERS:
        return provider
    return "unknown"


def _print_missing_requests_help() -> None:
    app_ver = _read_application_version_fallback()
    print(
        f"usage: kyouka_asset_explorer.py [-h] [--app-version] [--gui | --cli] "
        f"[--no-config | --config PATH] ...\n\n"
        f"PriconneRe:TL — Kyouka Asset Explorer v{app_ver} - GUI & CLI\n\n"
        f"Common options:\n"
        f"  -h, --help                 Show this help message and exit\n"
        f"  --app-version              Show the application version and exit\n"
        f"  --gui                      Launch the desktop GUI (default)\n"
        f"  --cli                      Launch the interactive terminal menu\n"
        f"  --no-config                Ignore saved config files and use defaults\n"
        f"  --config PATH              Load settings from an explicit JSON file\n"
        f"  --manifest PATTERN         Download/sync CDN manifests (--json supported)\n"
        f"  --list-bundles             List CDN manifest entries read-only (--json)\n"
        f"  --update-master-db         Update Master DB headlessly (--json)\n"
        f"  --export-unit-jsonl ID     Export per-unit Japanese Master DB JSONL\n"
        f"  --normalize-bundle-names   Preview/apply canonical bundle prefixes\n"
        f"  --revert-bundle-names      Revert a canonical bundle rename batch\n"
        f"  --atlas-slice / --atlas-compare / --atlas-rebuild\n"
        f"                             Offline PNG atlas utility\n\n"
        f"Note: install dependencies with 'python -m pip install -r requirements.txt' "
        f"for full CLI options and CDN operations."
    )


def _ensure_requests(args: Sequence[str] = ()) -> None:
    if importlib.util.find_spec("requests") is None:
        if "--help" in args or "-h" in args:
            _configure_console_streams(force_utf8=False)
            _print_missing_requests_help()
            sys.exit(0)
        if "--app-version" in args and not _has_strict_island_option(args):
            _configure_console_streams(force_utf8=False)
            print(
                f"PriconneRe:TL — Kyouka Asset Explorer v{_read_application_version_fallback()}"
            )
            sys.exit(0)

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
            _configure_console_streams(force_utf8=True)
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
                    "provider": _read_configured_master_db_provider_fallback(args),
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
        _configure_console_streams(force_utf8=False)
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
    _configure_console_streams(force_utf8="--json" in args)
    _ensure_requests(args)

    # Zero arguments or standalone --gui -> launch Desktop GUI (with CLI fallback
    # only when launched with zero arguments). Any --gui combined with other flags
    # is forwarded to src.cli.main() for symmetric exit-2 validation.
    if not args or all(item == "--gui" for item in args):
        tk = None
        try:
            import tkinter as tk

            from src.gui import launch_gui

            launch_gui()
            return
        except Exception as exc:
            if "--gui" in args:
                print(f"[ERROR] Unable to open the GUI: {exc}", file=sys.stderr)
                sys.exit(1)
            gui_exc_types = (tk.TclError, RuntimeError) if tk is not None else (RuntimeError,)
            if not isinstance(exc, ImportError) and not (
                isinstance(exc, gui_exc_types)
                and any(marker in str(exc).casefold() for marker in (
                    "no display", "couldn't connect to display", "cannot open display",
                    "display name", "missing display", "headless", "init.tcl", "tk.tcl",
                ))
            ):
                raise
            print(
                f"[INFO] GUI is unavailable ({exc}). Falling back to the interactive CLI...\n",
                file=sys.stderr,
            )
            from src.cli import run_interactive

            run_interactive()
            return

    from src.cli import main as cli_main

    cli_main(args)


if __name__ == "__main__":
    main()
