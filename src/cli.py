#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
src/cli.py
==========
Interactive CLI for PriconneRe:TL — Kyouka Asset Explorer.
Eliminates manual script editing, integrates the Cygames asset glossary,
provides upfront download/converter configuration, dry-run previews,
and failed-download retries.
"""

from __future__ import annotations

import argparse
import math
import sys

from . import __version__
from .bundle_content_index import BundleContentProfile
from .bundle_renamer import VALID_RENAME_MODES
from .config import (
    LEGACY_SETTINGS_PATH,
    MAX_DOWNLOAD_WORKERS,
    SETTINGS_PATH,
    Config,
    DownloadMode,
    RuntimeSettings,
    normalize_image_format,
)
from .dataminer import DataminePreview, Dataminer, DatamineSummary
from .files.file_container import compile_filter
from .glossary import (
    ASSET_GLOSSARY,
    decode_unit_id,
    explain_asset_name,
    explain_manifest_name,
    search_glossary,
)
from .preset_resolver import resolve_preset_targets

PRESETS: list[dict[str, str]] = [
    {
        "label": "Master Data (CDB) — Raw CDN acquisition",
        "manifest_filter": "assetmanifest",
        "assetbundle_filter": r"^masterdata_master_.*\.cdb(?:\.sig)?$",
        "file_filter": "",
        "target_family": "cdb",
        "cdn": "a/",
        "desc": (
            "Acquire only live-manifest Master Data CDB files and .sig companions as opaque raw bytes. "
            "Preview is required; exact manifest size and content MD5 are verified. No Unity parsing, "
            "decryption, or conversion is performed."
        ),
    },
    {
        "label": "Story Dialogue Scripts (storydata -> .json)",
        "manifest_filter": r"^storydata2_assetmanifest$",
        "assetbundle_filter": r"^storydata_\d+\.unity3d$",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "ADV story dialogue script bundles only (~9,541 targets / ~76.9 MiB; excludes CGs, Spine, "
            "and movie subtitles). Pair with Storydata (.json) conversion."
        ),
    },
    {
        "label": "Movie Subtitles (storydata_movie_)",
        "manifest_filter": r"^storydata2_assetmanifest$",
        "assetbundle_filter": r"^storydata_movie_",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "Anime and cutscene subtitle bundles from storydata2_assetmanifest (~477 targets / ~1.17 MiB). "
            "Enable Storydata (.json) or TextAssets (.txt) conversion to export .subtitle.json files."
        ),
    },
    {
        "label": "Bond Dialogue (lipsync_love_)",
        "manifest_filter": r"^lipsyncothers2_assetmanifest$",
        "assetbundle_filter": r"^lipsyncothers_lipsync_love_\d+\.unity3d$",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "Character bond dialogue bundles from lipsyncothers2_assetmanifest (~356 targets / ~1.5 MiB). "
            "Narrow AssetBundle Filter to a unit ID (e.g. 1413) or swap 'love' for 'gacha' (~356 targets). "
            "Enable TextAssets (.txt) conversion to export structured .lipsync.json files."
        ),
    },
    {
        "label": "NGUI UI Texture Atlases (atlasngui)",
        "manifest_filter": r"^atlasngui2_assetmanifest$",
        "assetbundle_filter": r"^atlasngui_",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "NGUI UI texture atlas bundles from atlasngui2_assetmanifest (~580 targets / ~138.4 MiB). "
            "Enable Images conversion to export sprite textures and .atlas.json metadata."
        ),
    },
    {
        "label": "Unit CG",
        "manifest_filter": r"^bg2_assetmanifest$",
        "assetbundle_filter": r"^bg_still_unit_[0-9]+\.unity3d$",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "Unit illustrations such as bg_still_unit_180931.unity3d. "
            "Enable Images (.png/.webp) to extract the artwork."
        ),
    },
    {
        "label": "Visual Novel Backgrounds (bg_bg_*)",
        "manifest_filter": r"^bg2_assetmanifest$",
        "assetbundle_filter": r"^bg_bg_",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "Story and menu background bundles only (~5,638 targets / ~1,372.2 MiB; excludes unit stills "
            "and profile cards). Enable Images (.png/.webp) conversion."
        ),
    },
    {
        "label": "Spine2D Chibi Rigs (spine)",
        "manifest_filter": r"^spine2_assetmanifest$",
        "assetbundle_filter": r"^spine_",
        "file_filter": "",
        "cdn": "a/",
        "desc": (
            "2D chibi skeletal animation bundles from spine2_assetmanifest (~8,563 targets / ~856.4 MiB). "
            "Use the Spine tab to assemble .skel rigs, or use Explorer for a single character."
        ),
    },
    {
        "label": "Character Voice Audio (v/ - vo_*)",
        "manifest_filter": r"^soundmanifest$",
        "assetbundle_filter": "",
        "file_filter": r"^vo_",
        "cdn": "v/",
        "desc": (
            "Story dialogue and character voice audio (.acb/.awb). Very large set (~25,038 targets / "
            "~30.2 GiB): narrow File Filter (e.g. ^vo_cmn_ or Unit ID) or use Explorer for one character."
        ),
    },
    {
        "label": "Background Music / BGM (b/ - bgm_*)",
        "manifest_filter": r"^soundmanifest$",
        "assetbundle_filter": "",
        "file_filter": r"^bgm_",
        "cdn": "b/",
        "desc": (
            "Game background music (.acb/.awb) from soundmanifest (~2,504 targets / ~4.0 GiB). "
            "Enable Audio (.wav) and configure Audio Codec via Settings -> Auto-Detect to convert."
        ),
    },
    {
        "label": "Sound Effects / SE (s/ - se_*)",
        "manifest_filter": r"^soundmanifest$",
        "assetbundle_filter": "",
        "file_filter": r"^se_",
        "cdn": "s/",
        "desc": (
            "UI, battle, and cutscene sound effects (.acb/.awb; ~3,345 targets / ~1.5 GiB; excludes "
            "ambient loops). Enable Audio (.wav) with vgmstream-cli to convert."
        ),
    },
    {
        "label": "Union Burst Cut-Ins (m/ - cutin_*)",
        "manifest_filter": r"^movie2manifest$",
        "assetbundle_filter": "",
        "file_filter": r"^cutin_",
        "cdn": "m/",
        "desc": (
            "Character Union Burst cut-in videos (.usm) from movie2manifest (~375 targets / ~993.5 MiB). "
            "Enable Video (.mp4) with UsmToolkit to convert. For per-character 3*/6* character_* "
            "animations or one character, use Explorer's UB / Char chip."
        ),
    },
    {
        "label": "Story Cutscene Videos (m/ - story_*)",
        "manifest_filter": r"^movie2manifest$",
        "assetbundle_filter": "",
        "file_filter": r"^story_",
        "cdn": "m/",
        "desc": (
            "Anime and story cutscene videos (.usm) from movie2manifest. Very large set (~1,057 targets / "
            "~63.7 GiB): preview or add a File Filter first, or pick episodes in Explorer; subtitles live "
            "in Movie Subtitles."
        ),
    },
    {
        "label": "All CDN Targets (* — clear filters)",
        "manifest_filter": "__CUSTOM__",
        "assetbundle_filter": "",
        "file_filter": "",
        "cdn": "*",
        "desc": "Desktop UI: clear all target filters and include every CDN root. CLI: enter custom filters manually.",
    },
]


def _compose_preset_extra_filter(base_filter: str, extra: str) -> str:
    """Safely narrow a preset regex with an additional CLI pattern.

    Validates ``base_filter`` and ``extra`` standalone, anchors and isolates
    both sides in lookaheads so top-level ``|``, ``$``-anchored bases, and
    unanchored bases all compose cleanly, and validates the final regex.
    """
    cleaned_extra = str(extra or "").strip()
    cleaned_base = str(base_filter or "").strip()
    if cleaned_base:
        compile_filter(cleaned_base)
    if not cleaned_extra:
        return cleaned_base
    compile_filter(cleaned_extra)
    if not cleaned_base:
        return cleaned_extra
    composed = f"^(?=.*?(?:{cleaned_base}))(?=.*?(?:{cleaned_extra}))"
    compile_filter(composed)
    return composed


def _format_bytes(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{num_bytes} B"


def _ask_yes_no(prompt: str, default: bool) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        ans = input(f"{prompt} [{hint}]: ").strip().lower()
        if not ans:
            return default
        if ans in {"y", "yes", "ya"}:
            return True
        if ans in {"n", "no"}:
            return False
        print("  Enter 'y' or 'n'.")


def _tool_status(path_exists: bool) -> str:
    return "AVAILABLE" if path_exists else "NOT FOUND"


def _print_settings_banner(settings: RuntimeSettings) -> None:
    mode_desc = {
        DownloadMode.SKIP: "SKIP when size matches (automatically redownload if corrupted)",
        DownloadMode.SKIP_ANY: "SKIP all existing files (fastest)",
        DownloadMode.REDOWNLOAD: "REDOWNLOAD and overwrite all files",
    }[settings.mode]

    if not settings.enable_convert:
        conv_desc = "OFF (raw downloads only)"
    else:
        enabled: list[str] = []
        if settings.convert_images:
            enabled.append(f"Image({settings.image_format})")
        if settings.convert_storydata:
            enabled.append("Storydata(.json)")
        if settings.convert_text:
            enabled.append("TextAssets(.txt)")
        if settings.convert_spine:
            enabled.append("Spine(.cysp)")
        if settings.convert_audio:
            enabled.append("Audio(.wav)")
        if settings.convert_video:
            enabled.append("Video(.mp4)")
        conv_desc = "ON -> " + (", ".join(enabled) if enabled else "no conversion types enabled")

    ver_desc = str(settings.version) if settings.version else "Auto-detect latest"
    print("\n------------------------------------------------------------")
    print("  ACTIVE SETTINGS (kyouka_config.json)")
    print("------------------------------------------------------------")
    print(f"  Output Folder  : {settings.resolve_output_dir().resolve()}")
    print(f"  Existing File Mode : {mode_desc}")
    print(f"  Converter      : {conv_desc}")
    print(
        f"  Asset Content  : {BundleContentProfile.label(settings.asset_content_profile)} "
        f"(strict cache-only={settings.skip_unindexed_content_bundles})"
    )
    print(
        f"  Stability       : workers={settings.max_workers}, "
        f"timeout={settings.connect_timeout}s/{settings.read_timeout}s, "
        f"retry={settings.max_retries}x"
    )
    print(f"  TruthVersion   : {ver_desc}")
    print("------------------------------------------------------------")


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


def _resolve_config_source(args: argparse.Namespace) -> str:
    if bool(getattr(args, "no_config", False)):
        return "no_config"
    if getattr(args, "config", None) is not None:
        return "explicit"
    return "default"


def _load_cli_settings(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
) -> tuple[RuntimeSettings, str]:
    """Load CLI settings respecting --no-config and --config PATH hermetically."""
    import json
    from pathlib import Path

    no_config = bool(getattr(args, "no_config", False))
    config_arg = getattr(args, "config", None)
    if no_config and config_arg is not None:
        parser.error("--no-config cannot be combined with --config")
    if no_config:
        return RuntimeSettings(), "no_config"
    if config_arg is not None:
        raw_path = str(config_arg).strip()
        if not raw_path:
            parser.error("--config requires a non-empty file path")
        target = Path(raw_path).expanduser()
        if not target.exists() or not target.is_file():
            parser.error(f"Config file was not found: {target}")
        try:
            parsed = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            parser.error(f"Config file could not be read as JSON ({target}): {exc}")
        if not isinstance(parsed, dict):
            parser.error(f"Config file must contain a JSON object: {target}")
        return RuntimeSettings.load(target), "explicit"
    return RuntimeSettings.load(), "default"


def configure_settings_wizard(settings: RuntimeSettings) -> RuntimeSettings:
    print("\n================ INITIAL SETTINGS ================")
    try:
        out_in = input(f"\n[0] Output folder for downloaded files [{settings.output_dir}]: ").strip()
        if out_in:
            settings.output_dir = out_in

        print("\n[1] Handling files that have already been downloaded:")
        print("    (1) Skip if the file exists and its size matches (redownload if corrupted) [Recommended]")
        print("    (2) Skip all existing files without checking their size (fastest)")
        print("    (3) Redownload and overwrite all files")
        mode_map = {
            "1": DownloadMode.SKIP.value,
            "2": DownloadMode.SKIP_ANY.value,
            "3": DownloadMode.REDOWNLOAD.value,
        }
        rev_map = {v: k for k, v in mode_map.items()}
        cur_mode_key = rev_map.get(settings.download_mode, "1")
        choice = input(f"    Choose [1-3, default {cur_mode_key}]: ").strip() or cur_mode_key
        settings.download_mode = mode_map.get(choice, DownloadMode.SKIP.value)

        print("\n[2] Conversion Settings (disabled unless explicitly enabled):")
        settings.enable_convert = _ask_yes_no(
            "    Enable automatic conversion after downloads finish?",
            settings.enable_convert,
        )
        if settings.enable_convert:
            vgm_ok = settings.resolve_vgmstream_path() is not None
            usm_path = settings.resolve_usmtoolkit_path()
            usm_adx_ok = (
                usm_path is not None
                and settings.resolve_usmtoolkit_adx_vgmstream_path(usm_path) is not None
            )
            if usm_path is None:
                usm_status_label = "not detected"
            elif usm_adx_ok:
                usm_status_label = "ready"
            else:
                usm_status_label = "partial (missing vgmstream\\test.exe for ADX audio)"
            settings.convert_images = _ask_yes_no(
                f"      - Convert Unity Images (.unity3d -> {settings.image_format})?",
                settings.convert_images,
            )
            if settings.convert_images:
                fmt = (
                    input(f"        Image format (.png / .webp / .jpg) [{settings.image_format}]: ").strip()
                    or settings.image_format
                )
                try:
                    fmt = normalize_image_format(fmt)
                except ValueError as exc:
                    try:
                        current_format = normalize_image_format(settings.image_format)
                    except ValueError:
                        current_format = ".png"
                    print(f"        {exc} Keeping {current_format}.")
                    fmt = current_format
                settings.image_format = fmt
                Config.image_format = fmt
            settings.convert_storydata = _ask_yes_no(
                "      - Convert Storydata Dialog (.unity3d -> .json)?",
                settings.convert_storydata,
            )
            settings.convert_text = _ask_yes_no(
                "      - Extract ordinary Unity TextAssets (.unity3d -> .txt)?",
                settings.convert_text,
            )
            settings.convert_spine = _ask_yes_no(
                "      - Extract Spine .cysp objects separately?",
                settings.convert_spine,
            )
            settings.convert_audio = _ask_yes_no(
                f"      - Convert Audio (.awb -> .wav) [vgmstream: {_tool_status(vgm_ok)}]?",
                settings.convert_audio,
            )
            settings.convert_video = _ask_yes_no(
                f"      - Convert Video (.usm -> .mp4) [UsmToolkit: {usm_status_label}]?",
                settings.convert_video,
            )

        print("\n[3] AssetBundle Content Filter:")
        profile_values = BundleContentProfile.choices()
        for idx, profile in enumerate(profile_values, start=1):
            print(f"    ({idx}) {BundleContentProfile.label(profile)}")
        current_profile = (
            profile_values.index(settings.asset_content_profile) + 1
            if settings.asset_content_profile in profile_values
            else 1
        )
        profile_choice = input(
            f"    Choose [1-{len(profile_values)}; default {current_profile}]: "
        ).strip()
        if profile_choice.isdigit() and 1 <= int(profile_choice) <= len(profile_values):
            settings.asset_content_profile = profile_values[int(profile_choice) - 1]
        settings.skip_unindexed_content_bundles = _ask_yes_no(
            "    Strict cache-only mode? Skip unknown bundles instead of one-time download/inspection",
            settings.skip_unindexed_content_bundles,
        )
        print(
            "    Note: the first scan must download unknown .unity3d containers once. "
            "A mixed bundle can still contain textures even when only text/story objects are extracted. "
            "Bundles with unparsed MonoBehaviour/ScriptableObject candidates are retained safely but not parsed."
        )

        print("\n[4] Stability Settings (reduce freezes and crashes):")
        w_in = input(
            f"    Number of parallel download workers (1 = safest; 2-4 recommended) [{settings.max_workers}]: "
        ).strip()
        if w_in.isdigit():
            settings.max_workers = max(1, min(12, int(w_in)))

        c_in = input(
            f"    Number of parallel conversion / parse processes (1-8) [{settings.max_convert_workers}]: "
        ).strip()
        if c_in.isdigit():
            settings.max_convert_workers = max(1, min(8, int(c_in)))

        t_in = input(f"    Read timeout per file (seconds) [{settings.read_timeout}]: ").strip()
        if t_in.isdigit():
            settings.read_timeout = max(5, int(t_in))

        r_in = input(f"    Number of retries after a failure [{settings.max_retries}]: ").strip()
        if r_in.isdigit():
            settings.max_retries = max(0, min(10, int(r_in)))

        v_hint = str(settings.version) if settings.version else "auto"
        v_in = input(
            f"    Manual TruthVersion (enter a number or 'auto' for automatic detection) [{v_hint}]: "
        ).strip()
        if v_in.lower() == "auto":
            settings.version = None
        elif v_in.isdigit():
            settings.version = int(v_in)
    except (EOFError, KeyboardInterrupt):
        print(
            "\n[INFO] Input closed; keeping current settings without saving.",
            file=sys.stderr,
        )
        return settings

    settings.save()
    print(f"\n[OK] Settings saved to {SETTINGS_PATH.resolve()}.")
    return settings


def _print_summary(summary: DatamineSummary) -> None:
    print("\n================ TASK SUMMARY ================")
    print(f"  Total Target      : {summary.total_targets}")
    print(f"  Downloaded : {summary.downloaded}")
    print(f"  Skipped : {summary.skipped}")
    print(f"  Download Failures    : {summary.failed_downloads}")
    print(f"  Excluded by Except   : {summary.excluded_targets}")
    print(f"  Content-filtered bundles: {summary.content_filtered_bundles}")
    print(f"  New content indexes   : {summary.content_indexed_bundles}")
    print(f"  Content scan warnings : {summary.content_scan_failures}")
    print(f"  Unknown skipped (cache-only): {summary.unknown_content_skipped}")
    if summary.converted or summary.skipped_convert or summary.failed_converts:
        print(f"  Converted : {summary.converted}")
        print(f"  Conversion Skips : {summary.skipped_convert}")
        print(f"  Conversion Failures    : {summary.failed_converts}")
    if summary.cancelled:
        print("  Status            : Cancelled by user (Ctrl+C)")
    if summary.failed_downloads > 0:
        print("  Info              : Failed files were recorded in 'failed_tasks.json' (use the Retry menu).")
    print("==================================================")


def _confirm_and_run(
    dm: Dataminer,
    settings: RuntimeSettings,
    *,
    manifest_filter: str,
    assetbundle_filter: str,
    file_filter: str,
    except_filter: str = "",
    literal: bool = False,
    cdn_path_filter: str = "*",
) -> None:
    print("\nChecking manifests and counting target files (preview)...")
    preview: DataminePreview = dm.preview_targets(
        manifest_filter=manifest_filter,
        assetbundle_filter=assetbundle_filter,
        file_filter=file_filter,
        except_filter=except_filter,
        literal=literal,
        cdn_path_filter=cdn_path_filter,
        settings=settings,
    )

    print(f"\nMatching manifests ({len(preview.matched_manifests)}):")
    for mname in preview.matched_manifests[:12]:
        print(f"  - {mname:<32} | {explain_manifest_name(mname)}")
    if len(preview.matched_manifests) > 12:
        print(f"  ... and {len(preview.matched_manifests) - 12} more manifests.")

    print(
        f"\nMatching files : {preview.total_files} "
        f"(Bundle: {len(preview.bundles)}, Audio: {len(preview.sounds)}, Video: {len(preview.movies)})"
    )
    print(f"Excluded by Except: {preview.excluded_targets}")
    print(f"Content profile  : {BundleContentProfile.label(preview.content_profile)}")
    print(f"Cached non-match : {preview.content_filtered_bundles} bundle(s) skipped before download")
    print(f"Unknown bundles  : {preview.unknown_content_bundles} queued for one-time scan")
    print(f"Strict skipped   : {preview.unknown_content_skipped} unindexed bundle(s)")
    if preview.content_scan_failures:
        print(f"Scan warnings    : {preview.content_scan_failures}")
    print(f"Estimated size  : {_format_bytes(preview.total_bytes)}")
    if preview.unknown_content_bundles:
        print(
            "Note: first-use candidates must be downloaded once to inspect their internal Unity objects. "
            "After indexing, known image-only/Spine-only bundles can be skipped before download."
        )

    if preview.total_files == 0:
        print("No files matched the selected filters.")
        return

    sample_names = (
        [b.name for b in preview.bundles[:5]]
        + [s.name for s in preview.sounds[:5]]
        + [m.name for m in preview.movies[:5]]
    )[:6]
    print("Sample files:")
    for name in sample_names:
        print(f"  * {name}")

    if not _ask_yes_no("\nContinue downloading with the active settings?", True):
        print("Cancelled.")
        return

    summary = dm.datamine(
        manifest_filter=manifest_filter,
        assetbundle_filter=assetbundle_filter,
        file_filter=file_filter,
        except_filter=except_filter,
        literal=literal,
        cdn_path_filter=cdn_path_filter,
        settings=settings,
        preview=preview,
    )
    _print_summary(summary)


def _preset_download_menu(dm: Dataminer, settings: RuntimeSettings) -> None:
    print("\n================ SELECT DOWNLOAD TARGET ================")
    print("Presets are verified against the active TruthVersion and restricted to their CDN root path.")
    for idx, preset in enumerate(PRESETS, start=1):
        print(f"  [{idx:>2}] [{preset['cdn']:<2}] {preset['label']}")
        print(f"            {preset['desc']}")
    print("  [ 0] Back")

    raw = input(f"\nChoose a number [0-{len(PRESETS)}]: ").strip()
    if raw == "0" or not raw:
        return
    if not raw.isdigit() or not (1 <= int(raw) <= len(PRESETS)):
        print("Invalid selection.")
        return

    selected = PRESETS[int(raw) - 1]
    if selected["manifest_filter"] == "__CUSTOM__":
        print("\nTips: Use Python regular expressions, or leave the field empty to match everything.")
        print("      Example manifests: bg, storydata, event, spine, unit, icon, sound, movie")
        manifest_filter = input("  manifest_filter    : ").strip()
        assetbundle_filter = input("  assetbundle_filter : ").strip()
        file_filter = input("  file_filter        : ").strip()
    else:
        try:
            candidates = dm.get_manifests(
                selected["manifest_filter"],
                base_dir=settings.resolve_output_dir(),
            )
            resolution = resolve_preset_targets(selected, candidates)
        except Exception as exc:
            print(f"Preset could not be verified against the active CDN: {exc}")
            print("No download was started. Use the Manifest Browser or Custom Filters.")
            return

        manifest_filter = resolution.manifest_filter
        assetbundle_filter = selected["assetbundle_filter"]
        file_filter = selected["file_filter"]
        print(
            f"Verified {resolution.total_targets:,} target(s) across "
            f"{len(resolution.manifest_names)} exact manifest(s): "
            f"{', '.join(resolution.manifest_names[:5])}"
        )
        if selected.get("target_family") == "cdb":
            print("Stage A Master Data (CDB) targets are locked to exact .cdb/.sig files.")
        else:
            extra = input(
                "Optional additional name pattern (bundle filename for a/ assets; target filename for audio/video; leave blank for all): "
            ).strip()
            if extra:
                try:
                    if selected["cdn"] in ("v/", "b/", "s/", "m/"):
                        file_filter = _compose_preset_extra_filter(file_filter, extra)
                    else:
                        assetbundle_filter = _compose_preset_extra_filter(
                            assetbundle_filter, extra
                        )
                except ValueError as exc:
                    print(f"Invalid additional name pattern: {exc}")
                    print("No download was started.")
                    return

    if selected.get("target_family") == "cdb":
        except_filter = ""
    else:
        except_filter = input(
            "Optional Except keywords (comma-separated; matching downloadable filenames are skipped): "
        ).strip()
    _confirm_and_run(
        dm,
        settings,
        manifest_filter=manifest_filter,
        assetbundle_filter=assetbundle_filter,
        file_filter=file_filter,
        except_filter=except_filter,
        cdn_path_filter=str(selected.get("cdn", "*") or "*"),
    )


def _browse_manifests_menu(dm: Dataminer, settings: RuntimeSettings) -> None:
    print("\nFetching the manifest list from the CDN...")
    manifests = dm.list_available_manifests(settings=settings)
    if not manifests:
        print("No manifests were found.")
        return

    kw = input("Filter manifest names (leave empty to show all): ").strip().lower()
    filtered = [m for m in manifests if not kw or kw in m.name.lower()]
    if not filtered:
        print(f"No manifests matched '{kw}'.")
        return

    print(f"\nManifest List ({len(filtered)} found):")
    for idx, manifest in enumerate(filtered, start=1):
        desc = explain_manifest_name(manifest.name)
        print(f"  [{idx:>3}] {manifest.name:<34} | {desc}")

    pick = input("\nChoose a manifest number to download (or 0 to cancel): ").strip()
    if not pick.isdigit() or int(pick) == 0:
        return
    pos = int(pick) - 1
    if not (0 <= pos < len(filtered)):
        print("Number out of range.")
        return

    chosen = filtered[pos]
    print(f"\nSelected: {chosen.name} ({explain_manifest_name(chosen.name)})")
    if chosen.name in ("soundmanifest", "movie2manifest"):
        bundle_filter = ""
        file_filter = input("Optional file_filter (regex; leave empty for all): ").strip()
    else:
        bundle_filter = input("Optional assetbundle_filter (regex; leave empty for all): ").strip()
        file_filter = input("Optional file_filter for extraction (regex; leave empty for all): ").strip()

    except_filter = input(
        "Optional Except keywords (comma-separated; matching downloadable filenames are skipped): "
    ).strip()
    _confirm_and_run(
        dm,
        settings,
        manifest_filter=f"^{chosen.name}$",
        assetbundle_filter=bundle_filter,
        file_filter=file_filter,
        except_filter=except_filter,
    )


def _glossary_menu() -> None:
    while True:
        print("\n=========== CYGAMES ASSET GLOSSARY & DECODER ===========")
        print("  [1] Main CDN Folder Map (a/, m/, v/, b/, s/)")
        print("  [2] Full Developer Codename List (hatsune, shiori, etc.)")
        print("  [3] Search the Glossary")
        print("  [4] Decode File Names / Paths / Story IDs (7 digits) / Unit IDs (6 digits)")
        print("  [0] Back")
        sub = input("Choose [0-4]: ").strip()

        if sub == "0" or not sub:
            return
        if sub == "1":
            print("\nCDN Folder Map:")
            for term in ASSET_GLOSSARY:
                if term.scope == "CDN Path":
                    print(f"  {term.code:<6} | {term.meaning}")
                    print(f"         -> {term.notes}")
        elif sub == "2":
            print("\nCodename & Term List:")
            for term in ASSET_GLOSSARY:
                print(f"  [{term.scope:<10}] {term.code:<16} -> {term.meaning}")
                print(f"               {term.notes}")
        elif sub == "3":
            kw = input("Search keyword: ").strip()
            results = search_glossary(kw)
            if not results:
                print("  No matching terms were found.")
            for term in results:
                print(f"  [{term.scope}] {term.code}: {term.meaning}")
                print(f"      {term.notes}")
        elif sub == "4":
            target = input("Enter an asset path, table name, or numeric ID: ").strip()
            if target:
                for line in explain_asset_name(target):
                    print(f"  * {line}")
        else:
            print("Invalid selection.")


def _skel_builder_menu(dm: Dataminer, settings: RuntimeSettings) -> None:
    print("\n=========== BUILD SPINE .SKEL FROM .CYSP ===========")
    uid_str = input("Enter a 6-digit Unit ID (for example, 100111; enter 0 to cancel): ").strip()
    if not uid_str or uid_str == "0":
        return
    if not uid_str.isdigit() or len(uid_str) != 6:
        print("Unit ID must be exactly 6 digits.")
        return
    print(f"Info Unit: {decode_unit_id(uid_str)}")
    if _ask_yes_no("Download the required Spine assets (000000 + common + unit) first?", False):
        summary = dm.download_spine_dependencies(int(uid_str), settings=settings)
        _print_summary(summary)
    try:
        dm.get_skel(int(uid_str))
    except Exception as exc:
        print(f"[ERROR] Failed to build .skel: {exc}")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=f"PriconneRe:TL — Kyouka Asset Explorer v{__version__} - GUI & CLI",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--app-version",
        action="version",
        version=f"PriconneRe:TL — Kyouka Asset Explorer v{__version__}",
        help="Show the application version and exit",
    )
    parser.add_argument("--gui", action="store_true", help="Launch the desktop GUI (default)")
    parser.add_argument("--cli", action="store_true", help="Launch the interactive terminal menu")
    config_group = parser.add_mutually_exclusive_group()
    config_group.add_argument(
        "--no-config",
        action="store_true",
        help="Use default settings without reading kyouka_config.json or CWD config files",
    )
    config_group.add_argument(
        "--config",
        metavar="PATH",
        default=None,
        help="Load settings from an explicit JSON configuration file",
    )
    parser.add_argument("--manifest", help="Filter manifest names")
    parser.add_argument("--bundle", default="", help="Filter asset bundles")
    parser.add_argument(
        "--bundle-list",
        metavar="PATH",
        default=None,
        help=(
            "Path to a UTF-8 newline-separated file of exact literal bundle names to match "
            "(mutually exclusive with --bundle and --literal)"
        ),
    )
    parser.add_argument(
        "--list-bundles",
        action="store_true",
        help="List matching published CDN manifest entries read-only without downloading files or writing to disk",
    )
    parser.add_argument("--file", default="", help="Filter files inside bundles, audio, or video")
    parser.add_argument(
        "--content-profile",
        choices=BundleContentProfile.choices(),
        help=(
            "Select AssetBundle contents: all, text_story, story, text, images, or spine. "
            "Unknown bundles are downloaded once and indexed unless strict cache-only mode is enabled."
        ),
    )
    parser.add_argument(
        "--skip-unindexed-content-bundles",
        action="store_true",
        help="Strict cache-only mode: skip AssetBundles with no cached content index (may miss new text).",
    )
    parser.add_argument(
        "--except",
        dest="except_filter",
        default="",
        help="Skip downloadable filenames containing any comma-separated keyword (case-insensitive)",
    )
    parser.add_argument(
        "--literal",
        action="store_true",
        help="Use literal search instead of regular expressions",
    )
    parser.add_argument(
        "--mode",
        choices=[m.value for m in DownloadMode],
        help="Existing file handling mode: skip, skip_any, or redownload",
    )
    parser.add_argument(
        "--convert",
        action="store_true",
        help="Enable conversion for this CLI run",
    )
    parser.add_argument(
        "--no-convert",
        action="store_true",
        help="Disable conversion (raw downloads only)",
    )
    parser.add_argument("--workers", type=int, help="Number of parallel download workers")
    parser.add_argument(
        "--convert-workers",
        type=int,
        help="Number of parallel parsing/conversion worker processes (1-8)",
    )
    parser.add_argument("--version", type=int, help="Override TruthVersion manually")
    parser.add_argument("--output", help="Download folder, new atlas output directory, or JSONL destination")
    unit_export = parser.add_argument_group("Per-Unit Master DB corpus export")
    unit_export.add_argument(
        "--export-unit-jsonl",
        type=int,
        default=None,
        metavar="UNIT_ID",
        help="Stream all Japanese Master DB entries linked to one Unit ID into --output JSONL",
    )
    unit_export.add_argument(
        "--db",
        default=None,
        metavar="PATH",
        help="Explicit read-only Master DB SQLite path for --export-unit-jsonl (defaults to active DB)",
    )
    unit_export.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow atomic overwrite of an existing --output file for --export-unit-jsonl",
    )
    names = parser.add_argument_group("Canonical bundle name utility")
    operations = names.add_mutually_exclusive_group()
    operations.add_argument("--normalize-bundle-names", metavar="DIR",
                            help="Preview adding canonical prefixes to local .unity3d files")
    operations.add_argument("--revert-bundle-names", metavar="DIR",
                            help="Preview undoing the latest rename batch")
    names.add_argument("--bundle-family", choices=VALID_RENAME_MODES,
                       help="Normalize a family recursively or detect both under DIR/a (default auto)")
    names.add_argument("--batch-id", metavar="ID", help="Choose a rename batch to revert")
    names.add_argument("--apply", action="store_true", help="Apply the rename or revert to disk")
    atlas = parser.add_argument_group("Offline PNG atlas utility")
    actions = atlas.add_mutually_exclusive_group()
    actions.add_argument("--atlas-slice", metavar="META", help="Slice upright PNGs into --output")
    actions.add_argument("--atlas-compare", metavar="META", help="Compare with --atlas-target")
    actions.add_argument("--atlas-rebuild", metavar="META", help="Rebuild PNG pages into --output")
    atlas.add_argument("--atlas-page", metavar="PNG", help="Override a single input page")
    atlas.add_argument("--atlas-target", metavar="META_OR_FOLDER", help="Atlas or tight sprite folder")
    atlas.add_argument("--atlas-target-page", metavar="PNG", help="Override a single target page")
    atlas.add_argument("--atlas-sprites", metavar="DIR", help="Partial tight replacements for Rebuild")
    atlas.add_argument("--restore-canvas", action="store_true", help="Restore margins for Slice inspection")
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Retry failed files recorded in failed_tasks.json",
    )
    parser.add_argument(
        "--explain",
        help="Explain an asset name, codename, Story ID, or Unit ID using the glossary, then exit",
    )
    parser.add_argument(
        "--resolve-alias",
        metavar="QUERY",
        help=(
            "Resolve a character, costume variant, Romaji, or feature alias using the "
            "read-only alias catalog, print structured JSON, then exit"
        ),
    )
    parser.add_argument(
        "--alias-db",
        metavar="PATH",
        help="Optional read-only master.db or decoded 0003.cdb SQLite path for --resolve-alias",
    )
    parser.add_argument(
        "--validate-sample",
        metavar="PATH",
        help="Run the read-only Parser Validation Lab on one local sample file",
    )
    parser.add_argument(
        "--inspect-cdb",
        "--extract-cdb",
        dest="inspect_cdb",
        metavar="PATH",
        help="Run the read-only Coneshell V3 CDB inspector on one local .cdb/.sig sample",
    )
    parser.add_argument(
        "--export-cdb-text",
        metavar="PATH",
        help="Read-only standalone non-Story text extraction from a V3 .cdb or decoded obfuscated .sqlite",
    )
    parser.add_argument(
        "--export-unity-text",
        metavar="PATH",
        help="Read-only standalone streaming JP text corpus export from a local .unity3d/.asset file or directory",
    )
    parser.add_argument(
        "--unity-overwrite",
        action="store_true",
        help="Allow atomic overwrite of existing --export-unity-text output files",
    )
    parser.add_argument(
        "--include-non-japanese",
        action="store_true",
        help="Include non-Japanese decoded strings in --export-unity-text outputs",
    )
    parser.add_argument(
        "--typetree-path",
        metavar="PATH",
        help=(
            "Optional read-only TypeTree JSON file/folder or DummyDll folder/file "
            "for stripped MonoBehaviour inspection/extraction"
        ),
    )
    parser.add_argument(
        "--export-dir",
        metavar="PATH",
        help="Destination directory for --export-cdb-text or --export-unity-text outputs and coverage JSON",
    )
    parser.add_argument(
        "--export-format",
        choices=("csv", "tsv", "json", "all"),
        default=None,
        help="Output format for --export-cdb-text or --export-unity-text (default: csv)",
    )
    parser.add_argument(
        "--export-categories",
        metavar="LIST",
        help=(
            "Comma-separated subset of homescreen,guildhouse,skill,monster,item,equipment,"
            "ex_equipment,furniture,caravan,profile_ui,talent_knight,abyss_deep or 'all' (default: all 12)"
        ),
    )
    parser.add_argument(
        "--export-scope",
        choices=("tier1", "tier1_plus_residual", "full_jp"),
        default=None,
        help=(
            "Extraction scope for --export-cdb-text: 'tier1' (default, 12 curated categories), "
            "'tier1_plus_residual' (Tier 1 + all remaining JP text), or 'full_jp' (anchor-free all JP text)"
        ),
    )
    parser.add_argument(
        "--expected-size",
        type=int,
        help="Optional manifest byte size for --validate-sample / --inspect-cdb",
    )
    parser.add_argument(
        "--expected-md5",
        help="Optional 32-character manifest content MD5 (not the CDN pool token)",
    )
    parser.add_argument(
        "--expected-sha256",
        help="Optional 64-character expected input SHA-256 for --validate-sample / --inspect-cdb",
    )
    parser.add_argument(
        "--expected-output-sha256",
        help="Optional 64-character expected decoded SQLite SHA-256 for V3 CDB inspection",
    )
    parser.add_argument(
        "--cdb-cert",
        metavar="PATH",
        help="Optional 472-byte VFS certificate for V3 CDB RSA verification",
    )
    parser.add_argument(
        "--cdb-tally",
        metavar="PATH",
        help="Optional 524-byte tally for V3 CDB RSA verification (first 472 bytes used)",
    )
    parser.add_argument(
        "--cdb-skip-signature",
        action="store_true",
        help="Explicitly skip V3 CDB RSA verification (outcome is partial; exit code 2)",
    )
    parser.add_argument(
        "--cdb-output",
        metavar="PATH",
        help="Optional destination path to atomically promote validated V3 SQLite output",
    )
    parser.add_argument(
        "--cdb-overwrite",
        action="store_true",
        help="Allow atomic overwrite of an existing --cdb-output regular file",
    )
    parser.add_argument(
        "--report-json",
        "--report",
        dest="report_json",
        metavar="PATH",
        help="Optional JSON report destination for --validate-sample / --inspect-cdb / --export-cdb-text / --export-unity-text",
    )
    parser.add_argument(
        "--max-objects",
        type=int,
        default=100_000,
        help="Maximum Unity objects to inspect (default: 100000; capped at 1000000)",
    )
    parser.add_argument(
        "--max-text-samples",
        type=int,
        default=20,
        help="Maximum Japanese text samples to include in the JSON report (default: 20; capped at 100)",
    )
    parser.add_argument(
        "--update-master-db",
        action="store_true",
        help="Check CDN/provider freshness and update the active Master DB headlessly, then exit",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit one UTF-8 JSON object for bundle naming, atlas, --export-unit-jsonl, --update-master-db, --list-bundles, or --manifest",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force Master DB re-fetch or local rebuild even if already current (requires --update-master-db)",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Check Master DB freshness without downloading or modifying local files (requires --update-master-db)",
    )
    parser.add_argument(
        "--lock-timeout",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Max seconds to wait for the Master DB update lock (default: 30; requires --update-master-db)",
    )
    return parser


def _summary_exit_code(summary: DatamineSummary) -> int:
    """Return a failing process status for failed or cancelled datamine work."""
    if summary.cancelled:
        return 130
    if summary.failed_downloads or summary.failed_converts:
        return 1
    return 0


def _run_update_master_db(args: argparse.Namespace, settings: RuntimeSettings) -> int:
    import contextlib
    import json
    from pathlib import Path

    from .cli_json_reports import sanitize_cli_error_message
    from .config import MASTER_DB_SOURCE_OFFICIAL_CDB, get_master_db_path
    from .db_updater import (
        DatabaseUpdateCancelledError,
        DatabaseUpdateError,
        DatabaseUpdater,
        MasterDbUpdateResult,
        bundled_database_candidates,
    )

    emit_json = bool(getattr(args, "json", False))
    force = bool(getattr(args, "force", False))
    check_only = bool(getattr(args, "check_only", False))
    raw_timeout = getattr(args, "lock_timeout", None)
    lock_timeout = 30.0 if raw_timeout is None else float(raw_timeout)

    _configure_console_streams(force_utf8=emit_json)

    def _on_log(level: str, message: str) -> None:
        print(f"[{str(level).upper()}] {message}", file=sys.stderr)

    active_source = str(
        getattr(settings, "master_db_source", MASTER_DB_SOURCE_OFFICIAL_CDB)
        or MASTER_DB_SOURCE_OFFICIAL_CDB
    )
    active_db = get_master_db_path(settings).expanduser().resolve()

    legacy_candidates: tuple[Path, ...] = ()
    if not check_only and active_source != MASTER_DB_SOURCE_OFFICIAL_CDB:
        legacy_candidates = (
            settings.resolve_output_dir() / "master.db",
            *bundled_database_candidates(),
        )

    updater: DatabaseUpdater | None = None
    result: MasterDbUpdateResult
    exit_code = 0

    def _fallback_snapshot() -> dict[str, object]:
        if updater is not None:
            try:
                return updater._snapshot_local_db_state()
            except Exception:  # noqa: BLE001, S110
                pass
        return {
            "truth_version": None,
            "sha256": None,
            "adapter_schema_version": None,
            "adapter_contract_sha256": None,
            "table_count": None,
            "rsa_signature_status": None,
            "aes_gcm_status": None,
        }

    redirect_ctx = (
        contextlib.redirect_stdout(sys.stderr)
        if emit_json
        else contextlib.nullcontext()
    )
    with redirect_ctx:
        try:
            updater = DatabaseUpdater.for_settings(settings, db_path=active_db)
            result = updater.ensure_latest_detailed(
                on_log=_on_log,
                legacy_candidates=legacy_candidates,
                force=force,
                check_only=check_only,
                lock_timeout=lock_timeout,
            )
            exit_code = 0
        except (KeyboardInterrupt, DatabaseUpdateCancelledError) as exc:
            snap = _fallback_snapshot()
            raw_err = str(exc).strip() or "Master DB update cancelled."
            err_text = sanitize_cli_error_message(raw_err, max_len=500)
            result = MasterDbUpdateResult(
                status="cancelled",
                updated=False,
                provider=updater.provider if updater is not None else active_source,
                db_path=updater.db_path if updater is not None else active_db,
                previous_truth_version=snap["truth_version"],
                truth_version=snap["truth_version"],
                previous_sha256=snap["sha256"],
                sha256=snap["sha256"],
                adapter_schema_version=snap["adapter_schema_version"],
                adapter_contract_sha256=snap["adapter_contract_sha256"],
                table_count=snap["table_count"],
                rsa_signature_status=snap["rsa_signature_status"],
                aes_gcm_status=snap["aes_gcm_status"],
                warnings=(),
                error=err_text,
            )
            exit_code = 130
        except Exception as exc:  # noqa: BLE001
            snap = _fallback_snapshot()
            raw_err = (
                str(exc)
                if isinstance(exc, DatabaseUpdateError)
                else f"{type(exc).__name__}: {exc}"
            )
            err_text = sanitize_cli_error_message(raw_err, max_len=500)
            result = MasterDbUpdateResult(
                status="error",
                updated=False,
                provider=updater.provider if updater is not None else active_source,
                db_path=updater.db_path if updater is not None else active_db,
                previous_truth_version=snap["truth_version"],
                truth_version=snap["truth_version"],
                previous_sha256=snap["sha256"],
                sha256=snap["sha256"],
                adapter_schema_version=snap["adapter_schema_version"],
                adapter_contract_sha256=snap["adapter_contract_sha256"],
                table_count=snap["table_count"],
                rsa_signature_status=snap["rsa_signature_status"],
                aes_gcm_status=snap["aes_gcm_status"],
                warnings=(),
                error=err_text,
            )
            exit_code = 1

    if emit_json:
        payload = result.to_json_dict(application_version=__version__)
        if payload.get("error"):
            payload["error"] = sanitize_cli_error_message(
                str(payload["error"]), max_len=500
            )
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(f"Master DB status  : {result.status} (updated={result.updated})")
        print(f"Provider          : {result.provider}")
        print(f"DB path           : {result.db_path}")
        print(
            f"TruthVersion      : {result.previous_truth_version or 'none'} -> "
            f"{result.truth_version or 'none'}"
        )
        if result.table_count is not None:
            print(f"Tables            : {result.table_count}")
        for warning in result.warnings:
            print(f"[WARNING] {warning}")
        if result.error:
            print(f"[ERROR] {result.error}")

    return exit_code


def _run_list_bundles(args: argparse.Namespace, settings: RuntimeSettings) -> int:
    import contextlib
    import json

    from .cli_json_reports import (
        BundleInventoryResult,
        classify_exception,
        load_bundle_name_list,
    )

    emit_json = bool(getattr(args, "json", False))
    manifest_filter = str(getattr(args, "manifest", "") or "")
    bundle_filter = str(getattr(args, "bundle", "") or "")
    bundle_list_path = getattr(args, "bundle_list", None)
    file_filter = str(getattr(args, "file", "") or "")
    except_filter = str(getattr(args, "except_filter", "") or "")
    literal = bool(getattr(args, "literal", False))
    explicit_version = getattr(args, "version", None)

    _configure_console_streams(force_utf8=emit_json)

    def _on_log(level: str, message: str) -> None:
        print(f"[{str(level).upper()}] {message}", file=sys.stderr)

    bundle_names: frozenset[str] | None = None
    if bundle_list_path is not None:
        try:
            bundle_names = load_bundle_name_list(bundle_list_path)
        except ValueError as exc:
            if emit_json:
                err_result = BundleInventoryResult(
                    status="error",
                    truth_version=str(explicit_version) if explicit_version is not None else None,
                    manifest_filter=manifest_filter,
                    manifests_matched=(),
                    complete=False,
                    error=classify_exception(exc, default_stage="request"),
                )
                print(
                    json.dumps(
                        err_result.to_json_dict(application_version=__version__),
                        ensure_ascii=False,
                    )
                )
                return 1
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    redirect_ctx = (
        contextlib.redirect_stdout(sys.stderr)
        if emit_json
        else contextlib.nullcontext()
    )
    with redirect_ctx:
        try:
            result = Dataminer.list_bundles_readonly(
                manifest_filter=manifest_filter,
                assetbundle_filter=bundle_filter,
                bundle_names=bundle_names,
                file_filter=file_filter,
                except_filter=except_filter,
                literal=literal,
                version=explicit_version,
                settings=settings,
                on_log=_on_log,
            )
        except KeyboardInterrupt as exc:
            result = BundleInventoryResult(
                status="cancelled",
                truth_version=str(explicit_version) if explicit_version is not None else None,
                manifest_filter=manifest_filter,
                manifests_matched=(),
                complete=False,
                error=classify_exception(exc, default_stage="cancelled"),
            )
        except Exception as exc:  # noqa: BLE001
            result = BundleInventoryResult(
                status="error",
                truth_version=str(explicit_version) if explicit_version is not None else None,
                manifest_filter=manifest_filter,
                manifests_matched=(),
                complete=False,
                error=classify_exception(exc, default_stage="manifest"),
            )

    if emit_json:
        print(
            json.dumps(
                result.to_json_dict(application_version=__version__),
                ensure_ascii=False,
            )
        )
    else:
        print(
            f"TruthVersion: {result.truth_version or 'unknown'} | "
            f"Status: {result.status} | Complete: {result.complete} | "
            f"Manifests: {len(result.manifests_matched)} | Entries: {len(result.entries)}"
        )
        for entry in result.entries:
            size_label = str(entry.size_bytes) if entry.size_bytes is not None else "-"
            print(f"{entry.manifest}\t{entry.raw_path}\t{size_label}")
        for warning in result.warnings:
            print(f"[WARNING] {warning}", file=sys.stderr)
        if result.error is not None:
            print(f"[ERROR] {result.error.message}", file=sys.stderr)

    if result.status == "ok":
        return 0
    if result.status == "cancelled":
        return 130
    return 1


def _run_sync_bundles_json(args: argparse.Namespace, settings: RuntimeSettings) -> int:
    import contextlib
    import json

    from .cli_json_reports import (
        BundleSyncItemResult,
        BundleSyncReport,
        CliJsonError,
        classify_exception,
        load_bundle_name_list,
    )
    from .dataminer import DatamineCallbacks

    _configure_console_streams(force_utf8=True)

    manifest_filter = str(getattr(args, "manifest", "") or "")
    bundle_filter = str(getattr(args, "bundle", "") or "")
    bundle_list_path = getattr(args, "bundle_list", None)
    file_filter = str(getattr(args, "file", "") or "")
    except_filter = str(getattr(args, "except_filter", "") or "")
    literal = bool(getattr(args, "literal", False))
    output_dir_str = settings.resolve_output_dir().as_posix()

    try:
        canonical_image_format = normalize_image_format(settings.image_format)
    except ValueError:
        canonical_image_format = ".png"

    effective_settings: dict[str, object] = {
        "config_source": _resolve_config_source(args),
        "mode": settings.mode.value,
        "enable_convert": bool(settings.enable_convert),
        "convert_images": bool(settings.enable_convert and settings.convert_images),
        "convert_text": bool(settings.enable_convert and settings.convert_text),
        "convert_storydata": bool(settings.enable_convert and settings.convert_storydata),
        "convert_spine": bool(settings.enable_convert and settings.convert_spine),
        "convert_audio": bool(settings.enable_convert and settings.convert_audio),
        "convert_video": bool(settings.enable_convert and settings.convert_video),
        "image_format": canonical_image_format,
        "flatten_extracted_output": bool(settings.flatten_extracted_output),
        "prefix_extracted_filenames": bool(settings.prefix_extracted_filenames),
        "content_profile": settings.asset_content_profile,
        "delete_raw_after_convert": False,
    }

    def _on_log(level: str, message: str) -> None:
        print(f"[{str(level).upper()}] {message}", file=sys.stderr)

    def _emit_report(report: BundleSyncReport) -> None:
        print(
            json.dumps(
                report.to_json_dict(application_version=__version__),
                ensure_ascii=False,
            )
        )

    truth_version_str: str | None = (
        str(settings.version) if settings.version is not None else None
    )
    matched_manifests: tuple[str, ...] = ()
    recorded_results: list[BundleSyncItemResult] = []
    warnings: list[str] = []

    with contextlib.redirect_stdout(sys.stderr):
        try:
            bundle_names: frozenset[str] | None = None
            if bundle_list_path is not None:
                bundle_names = load_bundle_name_list(bundle_list_path)
            compile_filter(manifest_filter, literal=literal)
            if bundle_names is None:
                compile_filter(bundle_filter, literal=literal)
            compile_filter(file_filter, literal=literal)
        except ValueError as exc:
            report = BundleSyncReport(
                status="error",
                truth_version=truth_version_str,
                manifest_filter=manifest_filter,
                manifests_matched=(),
                output_dir=output_dir_str,
                effective_settings=effective_settings,
                complete=False,
                results=(),
                warnings=(),
                error=classify_exception(exc, default_stage="request"),
            )
            exit_code = 1
        else:
            try:
                dm = Dataminer(version=settings.version, settings=settings, on_log=_on_log)
                truth_version_str = str(dm.version)
                callbacks = DatamineCallbacks(on_log=_on_log)
                preview = dm.preview_targets(
                    manifest_filter=manifest_filter,
                    assetbundle_filter=bundle_filter,
                    bundle_names=bundle_names,
                    file_filter=file_filter,
                    except_filter=except_filter,
                    literal=literal,
                    settings=settings,
                    callbacks=callbacks,
                )
                matched_manifests = tuple(preview.matched_manifests)
                manifest_cli_errors: list[CliJsonError] = []
                for m_name, m_msg, m_exc in preview.manifest_errors:
                    err_obj = (
                        classify_exception(m_exc, default_stage="manifest")
                        if m_exc is not None
                        else CliJsonError("manifest", "unknown", "unknown", m_msg[:500])
                    )
                    manifest_cli_errors.append(err_obj)
                    warnings.append(f"Manifest {m_name} failed: {err_obj.message}")

                if preview.cancelled:
                    report = BundleSyncReport(
                        status="cancelled",
                        truth_version=truth_version_str,
                        manifest_filter=manifest_filter,
                        manifests_matched=matched_manifests,
                        output_dir=output_dir_str,
                        effective_settings=effective_settings,
                        complete=False,
                        results=(),
                        warnings=tuple(warnings),
                        error=CliJsonError(
                            stage="cancelled",
                            cause_code="cancelled",
                            retryable=False,
                            message="Sync cancelled by user.",
                        ),
                    )
                    exit_code = 130
                elif not matched_manifests and not manifest_cli_errors:
                    report = BundleSyncReport(
                        status="no_manifest",
                        truth_version=truth_version_str,
                        manifest_filter=manifest_filter,
                        manifests_matched=(),
                        output_dir=output_dir_str,
                        effective_settings=effective_settings,
                        complete=False,
                        results=(),
                        warnings=tuple(warnings),
                        error=CliJsonError(
                            stage="manifest",
                            cause_code="bad_request",
                            retryable=False,
                            message=(
                                f"No manifests matched filter '{manifest_filter}' "
                                f"for TruthVersion {truth_version_str}."
                            ),
                        ),
                    )
                    exit_code = 1
                else:
                    summary = dm.datamine(
                        manifest_filter=manifest_filter,
                        assetbundle_filter=bundle_filter,
                        bundle_names=bundle_names,
                        file_filter=file_filter,
                        except_filter=except_filter,
                        literal=literal,
                        settings=settings,
                        preview=preview,
                        callbacks=callbacks,
                        sync_recorder=recorded_results,
                    )
                    results_tuple = tuple(recorded_results)
                    if summary.cancelled:
                        report = BundleSyncReport(
                            status="cancelled",
                            truth_version=truth_version_str,
                            manifest_filter=manifest_filter,
                            manifests_matched=matched_manifests,
                            output_dir=output_dir_str,
                            effective_settings=effective_settings,
                            complete=False,
                            results=results_tuple,
                            warnings=tuple(warnings),
                            error=CliJsonError(
                                stage="cancelled",
                                cause_code="cancelled",
                                retryable=False,
                                message="Sync cancelled by user.",
                            ),
                        )
                        exit_code = 130
                    elif manifest_cli_errors and not results_tuple:
                        report = BundleSyncReport(
                            status="error",
                            truth_version=truth_version_str,
                            manifest_filter=manifest_filter,
                            manifests_matched=matched_manifests,
                            output_dir=output_dir_str,
                            effective_settings=effective_settings,
                            complete=False,
                            results=(),
                            warnings=tuple(warnings),
                            error=manifest_cli_errors[0],
                        )
                        exit_code = 1
                    elif not results_tuple:
                        report = BundleSyncReport(
                            status="no_matches",
                            truth_version=truth_version_str,
                            manifest_filter=manifest_filter,
                            manifests_matched=matched_manifests,
                            output_dir=output_dir_str,
                            effective_settings=effective_settings,
                            complete=True,
                            results=(),
                            warnings=tuple(warnings),
                            error=None,
                        )
                        exit_code = 0
                    else:
                        failed_items = [
                            item
                            for item in results_tuple
                            if item.download_status == "failed"
                            or item.conversion_status == "failed"
                        ]
                        has_manifest_err = bool(manifest_cli_errors)
                        complete_flag = not has_manifest_err
                        if not failed_items and not has_manifest_err:
                            report = BundleSyncReport(
                                status="ok",
                                truth_version=truth_version_str,
                                manifest_filter=manifest_filter,
                                manifests_matched=matched_manifests,
                                output_dir=output_dir_str,
                                effective_settings=effective_settings,
                                complete=True,
                                results=results_tuple,
                                warnings=tuple(warnings),
                                error=None,
                            )
                            exit_code = 0
                        else:
                            first_item_err = next(
                                (item.error for item in failed_items if item.error is not None),
                                None,
                            )
                            base_err = first_item_err or (
                                manifest_cli_errors[0] if manifest_cli_errors else None
                            )
                            total_matched = len(results_tuple)
                            fail_count = len(failed_items)
                            if fail_count == total_matched:
                                status_val = "error"
                            else:
                                status_val = "partial"
                            if fail_count > 0:
                                job_msg = (
                                    f"{fail_count} of {total_matched} matched bundle(s) failed."
                                )
                            else:
                                job_msg = (
                                    f"{len(manifest_cli_errors)} matched manifest(s) failed to load."
                                )
                            job_err = CliJsonError(
                                stage=base_err.stage if base_err is not None else "download",
                                cause_code=base_err.cause_code if base_err is not None else "unknown",
                                retryable=base_err.retryable if base_err is not None else "unknown",
                                message=job_msg,
                            )
                            report = BundleSyncReport(
                                status=status_val,
                                truth_version=truth_version_str,
                                manifest_filter=manifest_filter,
                                manifests_matched=matched_manifests,
                                output_dir=output_dir_str,
                                effective_settings=effective_settings,
                                complete=complete_flag,
                                results=results_tuple,
                                warnings=tuple(warnings),
                                error=job_err,
                            )
                            exit_code = 1
            except KeyboardInterrupt as exc:
                report = BundleSyncReport(
                    status="cancelled",
                    truth_version=truth_version_str,
                    manifest_filter=manifest_filter,
                    manifests_matched=matched_manifests,
                    output_dir=output_dir_str,
                    effective_settings=effective_settings,
                    complete=False,
                    results=tuple(recorded_results),
                    warnings=tuple(warnings),
                    error=classify_exception(exc, default_stage="cancelled"),
                )
                exit_code = 130
            except Exception as exc:  # noqa: BLE001
                err_stage = "version" if truth_version_str is None else "manifest"
                classified = classify_exception(exc, default_stage=err_stage)
                is_cancel = classified.cause_code == "cancelled"
                report = BundleSyncReport(
                    status="cancelled" if is_cancel else "error",
                    truth_version=truth_version_str,
                    manifest_filter=manifest_filter,
                    manifests_matched=matched_manifests,
                    output_dir=output_dir_str,
                    effective_settings=effective_settings,
                    complete=False,
                    results=tuple(recorded_results),
                    warnings=tuple(warnings),
                    error=classified,
                )
                exit_code = 130 if is_cancel else 1

    _emit_report(report)
    return exit_code


def _run_noninteractive(args: argparse.Namespace, settings: RuntimeSettings) -> int:
    if getattr(args, "update_master_db", False):
        return _run_update_master_db(args, settings)
    if getattr(args, "list_bundles", False):
        return _run_list_bundles(args, settings)

    export_unity_target = getattr(args, "export_unity_text", None)
    if export_unity_target:
        from .unity_text_export import (
            export_unity_bundle_texts,
            format_unity_export_summary,
        )

        report = export_unity_bundle_texts(
            export_unity_target,
            args.export_dir,
            export_format=getattr(args, "export_format", None) or "csv",
            include_non_japanese=bool(getattr(args, "include_non_japanese", False)),
            overwrite=bool(getattr(args, "unity_overwrite", False)),
            max_objects=min(1_000_000, max(1, int(getattr(args, "max_objects", 100_000)))),
            report_json_path=getattr(args, "report_json", None),
            typetree_path=getattr(args, "typetree_path", None),
        )
        print(format_unity_export_summary(report))
        return int(report.get("exit_code", 1))

    export_cdb_target = getattr(args, "export_cdb_text", None)
    if export_cdb_target:
        from .cdb_anchor_map import (
            export_cdb_nonstory_texts,
            format_cdb_export_summary,
        )
        from .coneshell_v3 import _write_json_atomic

        raw_categories = getattr(args, "export_categories", None)
        if raw_categories is not None:
            parsed_cats = [
                item.strip().lower() for item in raw_categories.split(",") if item.strip()
            ]
            categories = None if "all" in parsed_cats else parsed_cats
        else:
            categories = None
        report = export_cdb_nonstory_texts(
            export_cdb_target,
            args.export_dir,
            categories=categories,
            export_format=getattr(args, "export_format", None) or "csv",
            export_scope=getattr(args, "export_scope", None) or "tier1",
            certificate_path=getattr(args, "cdb_cert", None),
            tally_path=getattr(args, "cdb_tally", None),
            skip_signature=bool(getattr(args, "cdb_skip_signature", False)),
            output_sqlite_path=getattr(args, "cdb_output", None),
            report_json_path=getattr(args, "report_json", None),
            overwrite=bool(getattr(args, "cdb_overwrite", False)),
            expected_size=getattr(args, "expected_size", None),
            expected_md5=getattr(args, "expected_md5", None),
            expected_sha256=getattr(args, "expected_sha256", None),
            expected_output_sha256=getattr(args, "expected_output_sha256", None),
        )
        print(format_cdb_export_summary(report))
        report_json = getattr(args, "report_json", None)
        if report_json:
            from pathlib import Path

            try:
                _write_json_atomic(
                    Path(report_json).expanduser(),
                    report,
                    overwrite=bool(getattr(args, "cdb_overwrite", False)),
                )
                print(f"JSON report: {Path(report_json).expanduser()}")
            except Exception as exc:
                print(f"[WARNING] JSON report could not be saved: {exc}", file=sys.stderr)
        if report.get("provenance_write_error"):
            print(
                f"[WARNING] Provenance JSON could not be saved: {report['provenance_write_error']}",
                file=sys.stderr,
            )
        return int(report.get("exit_code", 1))

    sample_target = getattr(args, "validate_sample", None) or getattr(args, "inspect_cdb", None)
    if sample_target:
        from .parser_lab import (
            format_parser_lab_summary,
            run_parser_lab,
            save_parser_lab_report,
        )

        report = None
        try:
            report = run_parser_lab(
                sample_target,
                expected_size=getattr(args, "expected_size", None),
                expected_md5=getattr(args, "expected_md5", None) or "",
                expected_sha256=getattr(args, "expected_sha256", None) or "",
                expected_output_sha256=getattr(args, "expected_output_sha256", None) or "",
                max_objects=getattr(args, "max_objects", 100_000),
                max_text_samples=getattr(args, "max_text_samples", 20),
                certificate_path=getattr(args, "cdb_cert", None),
                tally_path=getattr(args, "cdb_tally", None),
                skip_signature=bool(getattr(args, "cdb_skip_signature", False)),
                output_sqlite_path=getattr(args, "cdb_output", None),
                overwrite=bool(getattr(args, "cdb_overwrite", False)),
                typetree_path=getattr(args, "typetree_path", None),
            )
            print(format_parser_lab_summary(report))
            report_json = getattr(args, "report_json", None)
            if report_json:
                try:
                    saved = save_parser_lab_report(report, report_json)
                    print(f"JSON report: {saved}")
                except (OSError, ValueError) as exc:
                    if report.output_promoted:
                        err_msg = f"JSON report could not be saved after output promotion: {exc}"
                        report.warnings.append(err_msg)
                        print(f"[WARNING] {err_msg}", file=sys.stderr)
                    else:
                        raise
        except (OSError, ValueError) as exc:
            print(f"[ERROR] Parser Validation Lab: {exc}")
            return 2
        return {
            "complete": 0,
            "partial": 2,
            "failed": 1,
            "unsupported": 3,
        }.get(report.outcome, 1)

    resolve_alias_query = getattr(args, "resolve_alias", None)
    if resolve_alias_query is not None:
        import json

        from .alias_catalog import AliasCatalog
        from .config import APP_ROOT, get_master_db_path

        _configure_console_streams(force_utf8=True)

        alias_db_arg = getattr(args, "alias_db", None)
        if alias_db_arg:
            try:
                from .alias_catalog import load_units_from_sqlite

                units = load_units_from_sqlite(alias_db_arg)
                catalog = AliasCatalog(units=units)
            except (OSError, ValueError) as exc:
                print(f"[ERROR] Alias DB could not be opened: {exc}", file=sys.stderr)
                return 2
        else:
            default_db = get_master_db_path(settings, app_root=APP_ROOT)
            if default_db.is_file():
                catalog = AliasCatalog.from_sqlite(default_db)
            else:
                catalog = AliasCatalog()

        resolution = catalog.resolve(resolve_alias_query)
        print(json.dumps(resolution.to_dict(), indent=2, ensure_ascii=False))
        return 0

    if args.explain:
        for line in explain_asset_name(args.explain):
            print(line)
        return 0

    if args.mode:
        settings.download_mode = args.mode
    if args.convert:
        settings.enable_convert = True
    if args.no_convert:
        settings.enable_convert = False
    if args.workers is not None:
        settings.max_workers = max(1, min(MAX_DOWNLOAD_WORKERS, args.workers))
    if args.convert_workers is not None:
        settings.max_convert_workers = max(1, min(8, args.convert_workers))
    if args.version:
        settings.version = args.version
    if args.output:
        settings.output_dir = args.output
    if args.content_profile is not None:
        settings.asset_content_profile = args.content_profile
    if args.skip_unindexed_content_bundles:
        settings.skip_unindexed_content_bundles = True
    if getattr(args, "typetree_path", None) is not None:
        settings.typetree_path = args.typetree_path

    if args.manifest is not None:
        if getattr(args, "json", False):
            return _run_sync_bundles_json(args, settings)
        bundle_list_path = getattr(args, "bundle_list", None)
        bundle_names: frozenset[str] | None = None
        if bundle_list_path is not None:
            from .cli_json_reports import load_bundle_name_list

            try:
                bundle_names = load_bundle_name_list(bundle_list_path)
            except ValueError as exc:
                print(f"[ERROR] {exc}", file=sys.stderr)
                return 2
        dm = Dataminer(version=settings.version, settings=settings)
        summary = dm.datamine(
            manifest_filter=args.manifest,
            assetbundle_filter=args.bundle,
            bundle_names=bundle_names,
            file_filter=args.file,
            except_filter=args.except_filter,
            literal=args.literal,
            settings=settings,
        )
        _print_summary(summary)
        return _summary_exit_code(summary)

    dm = Dataminer(version=settings.version, settings=settings)

    if args.retry_failed:
        summary = dm.retry_failed(settings=settings)
        _print_summary(summary)
        return _summary_exit_code(summary)

    return 0


def _print_cli_help() -> None:
    print("\n================ KYOUKA ASSET EXPLORER HELP ================")
    print(f"PriconneRe:TL — Kyouka Asset Explorer v{__version__}")
    print("Created by Cornelia · Princess Connect! Re:Dive")
    print("Browse, download, and convert Princess Connect! Re:Dive assets")
    print("using CDN manifests and local files.")
    print()
    print("Main workflow:")
    print("  1. Choose a preset or browse CDN manifests.")
    print("  2. Preview matching files and estimated download size.")
    print("  3. Review file handling and conversion settings.")
    print("  4. Choose an AssetBundle content profile (--content-profile text_story/text/story/images/spine).")
    print("  5. Unknown bundles are downloaded once for indexing; later runs can skip non-matching bundles.")
    print("  6. Optionally exclude comma-separated keywords with the --except argument.")
    print("  7. Start the download, then inspect the activity summary.")
    print()
    print("Optional converters:")
    print("  UnityPy       - Unity AssetBundle extraction (.unity3d)")
    print("  vgmstream-cli - Audio conversion (.awb to .wav)")
    print("  UsmToolkit    - Video conversion (.usm to .mp4)")
    print()
    print("Parser Validation Lab & Read-Only Coneshell V3 CDB Inspector:")
    print("  python kyouka_asset_explorer.py --validate-sample path/to/sample.unity3d")
    print("  python kyouka_asset_explorer.py --inspect-cdb path/to/masterdata_master_0003.cdb --cdb-cert cert.bin --cdb-output decoded.sqlite")
    print("  python kyouka_asset_explorer.py --export-cdb-text path/to/masterdata_master_0003.cdb --export-dir out_text --export-format csv --cdb-cert cert.bin")
    print("  python kyouka_asset_explorer.py --export-unity-text path/to/bundles_or_file.unity3d --export-dir out_unity --export-format all")
    print("  python kyouka_asset_explorer.py --update-master-db --json")
    print("  Add --export-scope tier1_plus_residual or --export-scope full_jp for schema-agnostic full JP extraction + cdb_jp_coverage.json.")
    print("  Add --expected-size N --expected-md5 HEX --expected-sha256 HEX to check manifest identity.")
    print("  Add --report-json report.json (or --report report.json) to save the staged diagnostic.")
    print("  Use --cdb-skip-signature for partial V3 extraction (exit code 2); 0004.cdb and .sig exit 3 (unsupported).")
    print()
    print("Use the --help option for command-line arguments.")
    print("============================================================")


def run_interactive(
    settings: RuntimeSettings | None = None,
    *,
    skip_first_run_wizard: bool = False,
) -> None:
    _configure_console_streams(force_utf8=False)
    print("============================================================")
    print(f"   PriconneRe:TL — Kyouka Asset Explorer v{__version__}")
    print("   Created by Cornelia · Princess Connect! Re:Dive")
    print("   Tips: Run 'python kyouka_asset_explorer.py' to open the desktop GUI.")
    print("============================================================")

    if settings is None:
        first_run = not SETTINGS_PATH.exists() and not LEGACY_SETTINGS_PATH.exists()
        settings = RuntimeSettings.load()
        if first_run and not skip_first_run_wizard:
            print("\nNo settings file was found. Please configure your preferences first.")
            settings = configure_settings_wizard(settings)

    dm: Dataminer | None = None

    def get_dm() -> Dataminer:
        nonlocal dm
        if dm is None or (settings.version is not None and dm.version != settings.version):
            dm = Dataminer(version=settings.version, settings=settings)
        else:
            dm.settings = settings
        return dm

    while True:
        _print_settings_banner(settings)
        failed_count = len(Dataminer.load_failed_records())
        retry_badge = f" ({failed_count} files)" if failed_count else ""

        print("  [1] Quick Download with Presets (CDN Glossary)")
        print("  [2] Browse CDN Manifest List (with Descriptions)")
        print("  [3] Configure Settings (Skip/Redownload, Conversion, Stability)")
        print("  [4] Open the Cygames Asset Glossary & Decoder")
        print(f"  [5] Retry Previously Failed Files{retry_badge}")
        print("  [6] Build Spine .skel from .cysp (Unit ID)")
        print("  [7] Help & About")
        print("  [0] Exit")

        try:
            choice = input("\nChoose a menu option [0-7]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExit.")
            return

        if choice == "0":
            print("Goodbye!")
            return
        if choice == "1":
            try:
                _preset_download_menu(get_dm(), settings)
            except Exception as exc:
                print(f"[ERROR] An error occurred: {exc}")
        elif choice == "2":
            try:
                _browse_manifests_menu(get_dm(), settings)
            except Exception as exc:
                print(f"[ERROR] An error occurred: {exc}")
        elif choice == "3":
            settings = configure_settings_wizard(settings)
            if dm is not None:
                dm.settings = settings
        elif choice == "4":
            _glossary_menu()
        elif choice == "5":
            if failed_count == 0:
                print("\nNo failed files are listed (failed_tasks.json is empty).")
            else:
                try:
                    summary = get_dm().retry_failed(settings=settings)
                    _print_summary(summary)
                except Exception as exc:
                    print(f"[ERROR] Unable to retry failed files: {exc}")
        elif choice == "6":
            try:
                _skel_builder_menu(get_dm(), settings)
            except Exception as exc:
                print(f"[ERROR] An error occurred: {exc}")
        elif choice == "7":
            _print_cli_help()
        else:
            print("Unknown selection. Enter a number from 0 to 7.")


def _run_atlas(parser: argparse.ArgumentParser, args: argparse.Namespace, argv: list[str]) -> int:
    import json
    from pathlib import Path

    from .atlas_utility import AtlasCancelled, compare_atlas, rebuild_atlas, slice_atlas

    operations = {
        "slice": (args.atlas_slice, {"--output"}, {"--restore-canvas"}),
        "compare": (args.atlas_compare, {"--atlas-target"}, {"--atlas-target-page"}),
        "rebuild": (args.atlas_rebuild, {"--atlas-sprites", "--output"}, set()),
    }
    operation = next((op for op, (meta, _, _) in operations.items() if meta is not None), None)
    if operation is None:
        parser.error("Atlas options require --atlas-slice, --atlas-compare, or --atlas-rebuild")
    metadata, required, optional = operations[operation]
    option = f"--atlas-{operation}"
    allowed = {option, "--atlas-page", "--json"} | required | optional
    # Inspect explicit switches, including values equal to downloader defaults.
    seen = set()
    for token in argv:
        if token.startswith("--"):
            flag = token.partition("=")[0]
            if flag not in allowed or flag in seen:
                parser.error(f"Unexpected or repeated option for {option}: {flag}")
            seen.add(flag)
    for flag in sorted(required | {option}):
        if flag not in seen:
            parser.error(f"{option} requires {flag}")
    for flag in seen - {"--restore-canvas", "--json"}:
        if not getattr(args, flag[2:].replace("-", "_")).strip():
            parser.error(f"{flag} requires a nonempty path")
    _configure_console_streams(force_utf8=bool(args.json))
    try:
        if operation == "slice":
            result = slice_atlas(metadata, args.output, page=args.atlas_page, restore_canvas=args.restore_canvas)
        elif operation == "compare":
            if args.atlas_target_page and Path(args.atlas_target).expanduser().is_dir():
                parser.error("--atlas-target-page requires a metadata target")
            result = compare_atlas(metadata, args.atlas_target, page=args.atlas_page,
                                   target_page=args.atlas_target_page)
        else:
            result = rebuild_atlas(metadata, args.atlas_sprites, args.output, page=args.atlas_page)
        payload = {"outcome": "ok", **vars(result)}
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001
        cancelled = isinstance(exc, (AtlasCancelled, KeyboardInterrupt))
        payload = {
            "operation": operation,
            "outcome": "cancelled" if cancelled else "error",
            "counts": {},
            "details": [],
            "diagnostics": [(str(exc) or type(exc).__name__)[:4096]],
        }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(f"Atlas {operation} {payload['outcome']}", *(f"{k}={v}" for k, v in payload["counts"].items()))
        for message in payload["diagnostics"]:
            print(message, file=sys.stderr)
        if operation == "compare":
            for row in payload["details"]:
                if row["status"] != "unchanged":
                    print(json.dumps(row, ensure_ascii=False))
    return {"ok": 0, "cancelled": 130}.get(payload["outcome"], 1)


_BUNDLE_NAME_FLAGS = {
    "--normalize-bundle-names", "--revert-bundle-names", "--bundle-family", "--batch-id", "--apply",
}
_UNIT_EXPORT_TRIGGER_FLAGS = {"--export-unit-jsonl", "--db", "--overwrite"}
_UNIT_EXPORT_ALLOWED_FLAGS = _UNIT_EXPORT_TRIGGER_FLAGS | {
    "--output", "--json", "--no-config", "--config",
}


def _run_export_unit_jsonl(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    import contextlib
    import json
    from pathlib import Path

    if args.export_unit_jsonl is None or args.export_unit_jsonl <= 0:
        parser.error("--export-unit-jsonl requires a positive integer UNIT_ID")
    if args.output is None or not str(args.output).strip():
        parser.error("--export-unit-jsonl requires a non-empty --output PATH")
    if args.db is not None and not str(args.db).strip():
        parser.error("--db cannot be empty")

    emit_json = bool(getattr(args, "json", False))
    unit_id = int(args.export_unit_jsonl)
    output_path = Path(str(args.output)).expanduser()
    overwrite = bool(getattr(args, "overwrite", False))

    loaded_settings: RuntimeSettings | None = None
    if args.db is None or getattr(args, "config", None) is not None:
        loaded_settings, _ = _load_cli_settings(parser, args)

    _configure_console_streams(force_utf8=emit_json)

    db_path_str = str(args.db) if args.db is not None else ""
    truth_version = ""
    db_source = ""
    status = "ok"
    unit_name = ""
    entry_count = 0
    tables_matched: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    error_text: str | None = None

    redirect_ctx = (
        contextlib.redirect_stdout(sys.stderr)
        if emit_json
        else contextlib.nullcontext()
    )
    with redirect_ctx:
        from .master_db_translation import (
            UnitExportCancelled,
            export_unit_translation_jsonl,
        )

        try:
            if args.db is not None:
                resolved_db = Path(str(args.db)).expanduser()
            else:
                from .config import get_master_db_path
                from .db_updater import DatabaseUpdater

                settings = loaded_settings if loaded_settings is not None else RuntimeSettings.load()
                resolved_db = get_master_db_path(settings).expanduser()
                db_source = str(getattr(settings, "master_db_source", "") or "")
                try:
                    snapshot = DatabaseUpdater.for_settings(
                        settings, db_path=resolved_db
                    )._snapshot_local_db_state()
                    truth_version = str(snapshot.get("truth_version") or "")
                except Exception:  # noqa: BLE001, S110
                    truth_version = ""
            db_path_str = str(resolved_db)

            report = export_unit_translation_jsonl(
                resolved_db,
                unit_id,
                output_path,
                overwrite=overwrite,
                db_truth_version=truth_version,
                db_source=db_source,
            )
            unit_name = report.unit_name
            db_path_str = str(report.db_path)
            output_path = report.output_path
            entry_count = report.entry_count
            tables_matched = report.tables_matched
            warnings = report.warnings
            if report.db_truth_version:
                truth_version = report.db_truth_version
        except (UnitExportCancelled, KeyboardInterrupt) as exc:
            status = "cancelled"
            error_text = (str(exc) or "Cancelled")[:4096]
        except Exception as exc:  # noqa: BLE001
            status = "error"
            error_text = (str(exc) or type(exc).__name__)[:4096]

    payload = {
        "schema_version": 1,
        "application_version": __version__,
        "command": "export_unit_jsonl",
        "status": status,
        "unit_id": unit_id,
        "unit_name": unit_name,
        "db_path": db_path_str,
        "truth_version": truth_version or None,
        "output_path": str(output_path),
        "entry_count": entry_count,
        "tables_matched": list(tables_matched),
        "warnings": list(warnings),
        "error": error_text,
    }
    if emit_json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        if status == "ok":
            label = f" ({unit_name})" if unit_name else ""
            print(
                f"Exported {entry_count:,} JSONL entries for Unit {unit_id}{label} "
                f"from {len(tables_matched)} table(s) to {output_path}"
            )
            for warn_msg in warnings:
                print(f"[WARN] {warn_msg}", file=sys.stderr)
        else:
            print(f"[ERROR] {error_text}", file=sys.stderr)
    return {"ok": 0, "cancelled": 130}.get(status, 1)


def _run_bundle_names(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    import json
    from pathlib import Path

    from .bundle_renamer import (
        BundleRenameCancelled,
        RenameReport,
        apply_bundle_renames,
        plan_bundle_renames,
        plan_bundle_revert,
        preview_report,
        revert_bundle_renames,
    )

    undo = args.revert_bundle_names is not None
    directory = args.revert_bundle_names if undo else args.normalize_bundle_names
    if directory is None or not directory.strip():
        parser.error("Provide --normalize-bundle-names DIR or --revert-bundle-names DIR")
    if undo and args.bundle_family is not None:
        parser.error("--bundle-family requires --normalize-bundle-names")
    if args.batch_id is not None and (not undo or not args.batch_id.strip()):
        parser.error("--batch-id requires a nonempty ID and --revert-bundle-names")
    mode = "revert" if undo else (args.bundle_family or "auto")
    _configure_console_streams(force_utf8=bool(args.json))
    try:
        if undo:
            if args.apply:
                report = revert_bundle_renames(directory, batch_id=args.batch_id)
            else:
                report = preview_report(plan_bundle_revert(directory, batch_id=args.batch_id))
        elif args.apply:
            report = apply_bundle_renames(directory, mode=mode)
        else:
            report = preview_report(plan_bundle_renames(directory, mode=mode))
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001
        cancelled = isinstance(exc, (BundleRenameCancelled, KeyboardInterrupt))
        report = RenameReport(
            "revert_bundle_names" if undo else "normalize_bundle_names", not args.apply,
            "cancelled" if cancelled else "error", Path(directory), mode, args.batch_id,
            None, {}, (), (), (str(exc) or type(exc).__name__)[:4096],
        )
    if args.json:
        print(json.dumps(report.to_json_dict(__version__), ensure_ascii=False))
    else:
        print("Preview" if report.dry_run else "Apply", report.command, report.outcome,
              *(f"{k}={v}" for k, v in report.counts.items()))
        if report.batch_id:
            print(f"Batch {report.batch_id}")
        for item in report.items:
            src, dst = item.source_rel, item.destination_rel
            if undo:
                src, dst = dst, src
            print(f"[{item.status}] {src} -> {dst}", item.reason)
        for message in report.warnings:
            print(message, file=sys.stderr)
        if report.error:
            print(report.error, file=sys.stderr)
    return {"ok": 0, "cancelled": 130}.get(report.outcome, 1)


def main(argv: list[str] | None = None) -> None:
    parser = _build_arg_parser()
    argv = list(sys.argv[1:] if argv is None else argv)
    _configure_console_streams(force_utf8="--json" in argv)
    flags = [token.partition("=")[0] for token in argv if token.startswith("-")]
    if _BUNDLE_NAME_FLAGS.intersection(flags):
        # Reject even early-exit argparse actions and options equal to their defaults.
        seen = set()
        for flag in flags:
            if flag in seen or (flag not in _BUNDLE_NAME_FLAGS and flag != "--json"):
                parser.error(f"Unexpected or repeated bundle naming option: {flag}")
            seen.add(flag)
        sys.exit(_run_bundle_names(parser, parser.parse_args(argv)))
    if _UNIT_EXPORT_TRIGGER_FLAGS.intersection(flags):
        seen = set()
        for flag in flags:
            if flag in seen or flag not in _UNIT_EXPORT_ALLOWED_FLAGS:
                parser.error(f"Unexpected or repeated unit corpus export option: {flag}")
            seen.add(flag)
        sys.exit(_run_export_unit_jsonl(parser, parser.parse_args(argv)))
    if "--app-version" in argv and any(
        item.startswith(("--atlas-", "--restore-canvas")) for item in argv
    ):
        parser.error("Atlas operations cannot be combined with --app-version")
    args = parser.parse_args(argv)
    if (args.normalize_bundle_names is not None or args.revert_bundle_names is not None
            or args.bundle_family is not None or args.batch_id is not None or args.apply):
        parser.error("Spell bundle naming options in full")
    if args.export_unit_jsonl is not None or args.db is not None or args.overwrite:
        parser.error("Spell unit corpus export options in full")
    if args.restore_canvas or any(k.startswith("atlas_") and v is not None for k, v in vars(args).items()):
        sys.exit(_run_atlas(parser, args, argv))

    has_gui = bool(getattr(args, "gui", False))
    has_cli = bool(getattr(args, "cli", False))
    has_sample_cmd = bool(getattr(args, "validate_sample", None) or getattr(args, "inspect_cdb", None))
    has_export_cdb = bool(getattr(args, "export_cdb_text", None))
    has_export_unity = bool(getattr(args, "export_unity_text", None))
    has_resolve_alias = getattr(args, "resolve_alias", None) is not None
    has_update_master_db = bool(getattr(args, "update_master_db", False))
    has_list_bundles = bool(getattr(args, "list_bundles", False))
    has_manifest_sync = getattr(args, "manifest", None) is not None and not has_list_bundles
    has_retry_failed = bool(getattr(args, "retry_failed", False))
    has_explain = bool(getattr(args, "explain", None))
    has_no_config = bool(getattr(args, "no_config", False))
    has_explicit_config = getattr(args, "config", None) is not None

    if has_gui and any(
        (
            has_cli,
            has_sample_cmd,
            has_export_cdb,
            has_export_unity,
            has_resolve_alias,
            has_update_master_db,
            has_list_bundles,
            has_manifest_sync,
            has_retry_failed,
            has_explain,
            has_no_config,
            has_explicit_config,
            bool(getattr(args, "bundle", "")),
            getattr(args, "bundle_list", None) is not None,
            bool(getattr(args, "file", "")),
            bool(getattr(args, "except_filter", "")),
            bool(getattr(args, "literal", False)),
            getattr(args, "mode", None) is not None,
            bool(getattr(args, "convert", False)),
            bool(getattr(args, "no_convert", False)),
            getattr(args, "workers", None) is not None,
            getattr(args, "convert_workers", None) is not None,
            getattr(args, "version", None) is not None,
            getattr(args, "output", None) is not None,
            getattr(args, "content_profile", None) is not None,
            bool(getattr(args, "skip_unindexed_content_bundles", False)),
            bool(getattr(args, "typetree_path", None)),
            bool(getattr(args, "json", False)),
            bool(getattr(args, "force", False)),
            bool(getattr(args, "check_only", False)),
            getattr(args, "lock_timeout", None) is not None,
            bool(getattr(args, "alias_db", None)),
            getattr(args, "export_dir", None) is not None,
            getattr(args, "export_format", None) is not None,
            getattr(args, "export_categories", None) is not None,
            getattr(args, "export_scope", None) is not None,
            bool(getattr(args, "unity_overwrite", False)),
            bool(getattr(args, "include_non_japanese", False)),
            getattr(args, "expected_size", None) is not None,
            bool(getattr(args, "expected_md5", None)),
            bool(getattr(args, "expected_sha256", None)),
            bool(getattr(args, "expected_output_sha256", None)),
            bool(getattr(args, "cdb_cert", None)),
            bool(getattr(args, "cdb_tally", None)),
            bool(getattr(args, "cdb_skip_signature", False)),
            bool(getattr(args, "cdb_output", None)),
            bool(getattr(args, "cdb_overwrite", False)),
            bool(getattr(args, "report_json", None)),
        )
    ):
        parser.error("--gui cannot be combined with CLI operation or filter options")

    selected_ops = sum(
        bool(x)
        for x in (
            getattr(args, "validate_sample", None),
            getattr(args, "inspect_cdb", None),
            getattr(args, "export_cdb_text", None),
            getattr(args, "export_unity_text", None),
            has_resolve_alias,
            has_update_master_db,
            has_list_bundles,
            has_manifest_sync,
            has_retry_failed,
            has_explain,
            has_cli,
            has_gui,
        )
    )
    if selected_ops > 1:
        parser.error(
            "Use only one operational mode: --gui, --cli, --manifest, --retry-failed, "
            "--explain, --validate-sample, --inspect-cdb, --export-cdb-text, "
            "--export-unity-text, --resolve-alias, --update-master-db, or --list-bundles"
        )
    if has_cli and any(
        (
            bool(getattr(args, "bundle", "")),
            getattr(args, "bundle_list", None) is not None,
            bool(getattr(args, "file", "")),
            bool(getattr(args, "except_filter", "")),
            bool(getattr(args, "literal", False)),
            getattr(args, "mode", None) is not None,
            bool(getattr(args, "convert", False)),
            bool(getattr(args, "no_convert", False)),
            getattr(args, "workers", None) is not None,
            getattr(args, "convert_workers", None) is not None,
            getattr(args, "version", None) is not None,
            getattr(args, "output", None) is not None,
            getattr(args, "content_profile", None) is not None,
            bool(getattr(args, "skip_unindexed_content_bundles", False)),
            bool(getattr(args, "typetree_path", None)),
        )
    ):
        parser.error("--cli cannot be combined with non-interactive download or filter options")
    if not has_update_master_db and (
        args.force or args.check_only or args.lock_timeout is not None
    ):
        parser.error(
            "--force, --check-only, and --lock-timeout require --update-master-db"
        )
    if args.json and not (
        has_update_master_db or has_list_bundles or args.manifest is not None
    ):
        parser.error(
            "--json requires --update-master-db, --list-bundles, --manifest, "
            "--normalize-bundle-names, --revert-bundle-names, or --export-unit-jsonl"
        )
    if args.convert and args.no_convert:
        parser.error("--convert cannot be combined with --no-convert")
    if args.version is not None and args.version <= 0:
        parser.error("--version must be a positive integer TruthVersion")
    if has_list_bundles:
        if args.manifest is None:
            parser.error("--list-bundles requires --manifest")
        if any(
            (
                args.gui,
                args.cli,
                args.retry_failed,
                bool(args.explain),
                args.mode is not None,
                args.convert,
                args.no_convert,
                args.workers is not None,
                args.convert_workers is not None,
                args.output is not None,
                args.content_profile is not None,
                args.skip_unindexed_content_bundles,
                bool(getattr(args, "typetree_path", None)),
            )
        ):
            parser.error(
                "--list-bundles cannot be combined with download, conversion, or interactive options"
            )
    if args.bundle_list is not None:
        if not (has_list_bundles or args.manifest is not None):
            parser.error("--bundle-list requires --list-bundles or --manifest")
        if bool(args.bundle) or args.literal:
            parser.error("--bundle-list cannot be combined with --bundle or --literal")
    if (
        args.json
        and args.manifest is not None
        and not has_list_bundles
        and any((args.gui, args.cli, args.retry_failed, bool(args.explain)))
    ):
        parser.error(
            "--manifest with --json cannot be combined with --gui, --cli, --retry-failed, or --explain"
        )
    if args.check_only and args.force:
        parser.error("--check-only cannot be combined with --force")
    if args.lock_timeout is not None and (
        not math.isfinite(args.lock_timeout) or args.lock_timeout <= 0
    ):
        parser.error("--lock-timeout must be a positive finite number of seconds")
    if has_update_master_db and any(
        (
            args.gui,
            args.cli,
            args.manifest is not None,
            args.retry_failed,
            bool(args.explain),
            bool(args.bundle),
            bool(args.file),
            bool(args.except_filter),
            args.literal,
            args.mode is not None,
            args.convert,
            args.no_convert,
            args.workers is not None,
            args.convert_workers is not None,
            args.version is not None,
            args.output is not None,
            args.content_profile is not None,
            args.skip_unindexed_content_bundles,
            bool(getattr(args, "typetree_path", None)),
        )
    ):
        parser.error(
            "--update-master-db cannot be combined with download, interactive, or filter options"
        )
    if args.alias_db and not has_resolve_alias:
        parser.error("--alias-db requires --resolve-alias")
    if has_export_cdb and not args.export_dir:
        parser.error("--export-cdb-text requires --export-dir")
    if has_export_unity and not args.export_dir:
        parser.error("--export-unity-text requires --export-dir")
    if not (has_export_cdb or has_export_unity) and (
        args.export_dir is not None or args.export_format is not None
    ):
        parser.error("--export-dir and --export-format require --export-cdb-text or --export-unity-text")
    if not has_export_cdb and args.export_categories is not None:
        parser.error("--export-categories requires --export-cdb-text")
    if not has_export_cdb and args.export_scope is not None:
        parser.error("--export-scope requires --export-cdb-text")
    if not has_export_unity and (args.unity_overwrite or args.include_non_japanese):
        parser.error("--unity-overwrite and --include-non-japanese require --export-unity-text")
    if getattr(args, "typetree_path", None) and not (
        args.validate_sample
        or has_export_unity
        or args.manifest is not None
        or args.retry_failed
    ):
        parser.error(
            "--typetree-path requires --validate-sample, --export-unity-text, --manifest, or --retry-failed"
        )
    if (
        args.export_scope == "full_jp"
        and args.export_categories is not None
        and bool(args.export_categories.strip())
    ):
        parser.error("--export-categories cannot be combined with --export-scope full_jp")
    if args.export_categories is not None:
        from .cdb_anchor_map import EXPORT_CATEGORIES

        raw_cats = [item.strip().lower() for item in args.export_categories.split(",") if item.strip()]
        valid_cats = set(EXPORT_CATEGORIES) | {"all"}
        invalid_cats = [cat for cat in raw_cats if cat not in valid_cats]
        if not raw_cats or invalid_cats:
            parser.error(
                "--export-categories must be 'all' or a non-empty comma-separated subset of: "
                + ", ".join(EXPORT_CATEGORIES)
            )
    if args.expected_size is not None and args.expected_size < 0:
        parser.error("--expected-size cannot be negative")
    if args.max_objects < 1:
        parser.error("--max-objects must be at least 1")
    if args.max_text_samples < 0:
        parser.error("--max-text-samples cannot be negative")
    if args.report_json and not (has_sample_cmd or has_export_cdb or has_export_unity):
        parser.error(
            "--report-json/--report requires --validate-sample, --inspect-cdb, "
            "--export-cdb-text, or --export-unity-text"
        )
    if (
        args.expected_size is not None
        or args.expected_md5
        or args.expected_sha256
        or args.expected_output_sha256
    ) and not (has_sample_cmd or has_export_cdb):
        parser.error(
            "--expected-size, --expected-md5, --expected-sha256, and --expected-output-sha256 "
            "require --validate-sample, --inspect-cdb, or --export-cdb-text"
        )
    if (
        args.cdb_cert
        or args.cdb_tally
        or args.cdb_skip_signature
        or args.cdb_output
        or args.cdb_overwrite
    ) and not (has_sample_cmd or has_export_cdb):
        parser.error("--cdb-* options require --validate-sample, --inspect-cdb, or --export-cdb-text")
    if args.cdb_cert and args.cdb_tally:
        parser.error("--cdb-cert and --cdb-tally cannot be combined")
    if args.cdb_skip_signature and (args.cdb_cert or args.cdb_tally):
        parser.error("--cdb-skip-signature cannot be combined with --cdb-cert or --cdb-tally")
    if args.cdb_overwrite and not args.cdb_output and not has_export_cdb:
        parser.error("--cdb-overwrite requires --cdb-output (or --export-cdb-text)")
    if not (has_sample_cmd or has_export_unity) and args.max_objects != 100_000:
        parser.error("--max-objects requires --validate-sample, --inspect-cdb, or --export-unity-text")
    if not has_sample_cmd and args.max_text_samples != 20:
        parser.error("--max-text-samples requires --validate-sample or --inspect-cdb")

    if has_update_master_db or has_list_bundles:
        # Read-only load of active user settings (provider, timeouts, output_dir);
        # never writes kyouka_config.json.
        settings, _ = _load_cli_settings(parser, args)
        code = _run_noninteractive(args, settings)
        sys.exit(code)

    if has_sample_cmd or has_export_cdb or has_export_unity or has_resolve_alias:
        # The local Parser Lab / CDB inspector / CDB text exporter / alias resolver
        # is independent of downloader/runtime settings unless --config is explicitly passed.
        if has_explicit_config:
            settings, _ = _load_cli_settings(parser, args)
        else:
            settings = RuntimeSettings()
        code = _run_noninteractive(args, settings)
        sys.exit(code)

    settings, config_source = _load_cli_settings(parser, args)
    if (
        args.explain
        or args.retry_failed
        or args.manifest is not None
        or args.content_profile is not None
        or args.skip_unindexed_content_bundles
    ):
        code = _run_noninteractive(args, settings)
        sys.exit(code)

    if config_source != "default":
        run_interactive(settings=settings, skip_first_run_wizard=True)
    else:
        run_interactive()


if __name__ == "__main__":
    main()
