from __future__ import annotations

import json
import logging
import re
import threading
import uuid
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import (
    DownloadMode,
    process_file_lock,
    replace_file_with_retry,
    runtime_state_path,
)
from .files.file_container import compile_filter, parse_exclude_terms


MAX_USER_PRESETS = 100
MAX_PRESET_NAME_LENGTH = 60
MAX_FILTER_LENGTH = 512
MAX_PATH_LENGTH = 1024
DEFAULT_LOCK_TIMEOUT_SECONDS = 5.0
_LOGGER = logging.getLogger(__name__)
_PRESET_LOCK = threading.RLock()
_FILTER_KEYS = ("manifest_filter", "assetbundle_filter", "file_filter", "except_filter")
_CANONICAL_CDN_ROOTS = ("a/", "v/", "b/", "s/", "m/")
_CANONICAL_CDN_ROOT_SET = frozenset(_CANONICAL_CDN_ROOTS)
# Acyclic snapshot of built-in preset labels (CLI PRESETS + GUI Delta Update) so
# user recipes cannot shadow built-ins without importing src.cli or src.gui.
BUILTIN_PRESET_NAMES: frozenset[str] = frozenset(
    {
        "Master Data (CDB) — Raw CDN acquisition",
        "Story Dialogue Scripts (storydata -> .json)",
        "Movie Subtitles (storydata_movie_)",
        "Bond Dialogue (lipsync_love_)",
        "NGUI UI Texture Atlases (atlasngui)",
        "Unit CG",
        "Visual Novel Backgrounds (bg_bg_*)",
        "Spine2D Chibi Rigs (spine)",
        "Character Voice Audio (v/ - vo_*)",
        "Background Music / BGM (b/ - bgm_*)",
        "Sound Effects / SE (s/ - se_*)",
        "Union Burst Cut-Ins (m/ - cutin_*)",
        "Story Cutscene Videos (m/ - story_*)",
        "All CDN Targets (* — clear filters)",
        "Delta Update — New / Changed Content",
    }
)
_PRESET_KINDS = frozenset({"download", "delta", "cdb"})
_CDB_EXPORT_CATEGORIES = (
    "homescreen",
    "guildhouse",
    "skill",
    "monster",
    "item",
    "equipment",
    "ex_equipment",
    "furniture",
    "caravan",
    "profile_ui",
    "talent_knight",
    "abyss_deep",
)
_CDB_EXPORT_FORMATS = frozenset({"csv", "tsv", "json", "all"})
_CDB_EXPORT_SCOPES = frozenset({"tier1", "tier1_plus_residual", "full_jp"})
_CDB_PATH_KEYS = (
    "cdb_cert_path",
    "cdb_tally_path",
    "cdb_output_sqlite_path",
    "cdb_export_dir",
)
_BOOLEAN_KEYS = (
    "literal",
    "skip_unindexed_content_bundles",
    "enable_convert",
    "convert_images",
    "convert_text",
    "convert_storydata",
    "convert_spine",
    "convert_audio",
    "convert_video",
    "flatten_extracted_output",
    "prefix_extracted_filenames",
)


class PresetStoreError(ValueError):
    """Raised when user_presets.json is corrupt or cannot be safely mutated."""


@contextmanager
def _preset_transaction_lock(
    path: Path,
    *,
    timeout: float = DEFAULT_LOCK_TIMEOUT_SECONDS,
) -> Iterator[None]:
    """Serialize preset read/modify/write transactions across threads and processes.

    Keep the lock file persistent: unlinking it after release can let another
    process lock a different inode at the same path. Raises ``TimeoutError`` if
    the file lock cannot be acquired within ``timeout`` seconds.
    """
    lock_path = path.with_name(f"{path.name}.lock")
    wait_seconds = max(0.0, float(timeout))
    with _PRESET_LOCK, process_file_lock(lock_path, timeout=wait_seconds):
        yield


def normalize_cdn_path_filter(raw_value: Any) -> str | None:
    """Validate and canonicalize ``*`` or any pipe-union of canonical CDN roots."""
    if raw_value is None:
        return "*"
    text = str(raw_value).strip().replace("\\", "/").casefold()
    if not text or text == "*":
        return "*"
    roots: set[str] = set()
    for part in text.split("|"):
        token = part.strip()
        if not token or token not in _CANONICAL_CDN_ROOT_SET:
            return None
        roots.add(token)
    if not roots:
        return None
    return "|".join(root for root in _CANONICAL_CDN_ROOTS if root in roots)


def _preset_path(path: Path | str | None = None) -> Path:
    return Path(path) if path is not None else runtime_state_path("user_presets.json")


def _validate_filters(preset: dict[str, Any]) -> None:
    for key in _FILTER_KEYS:
        value = str(preset.get(key, "") or "")
        if len(value) > MAX_FILTER_LENGTH:
            raise ValueError(f"{key} exceeds the {MAX_FILTER_LENGTH}-character preset limit.")
        if key != "except_filter":
            compile_filter(value, literal=bool(preset.get("literal", False)))
    parse_exclude_terms(str(preset.get("except_filter", "") or ""))
    for key in _CDB_PATH_KEYS:
        value = str(preset.get(key, "") or "")
        if len(value) > MAX_PATH_LENGTH:
            raise ValueError(f"{key} exceeds the {MAX_PATH_LENGTH}-character path limit.")


def _normalize_cdb_categories(raw_value: Any) -> list[str]:
    if raw_value is None:
        return list(_CDB_EXPORT_CATEGORIES)
    if isinstance(raw_value, str):
        items = [part.strip().casefold() for part in raw_value.split(",")]
    elif isinstance(raw_value, (list, tuple)):
        items = [str(part or "").strip().casefold() for part in raw_value]
    else:
        return list(_CDB_EXPORT_CATEGORIES)
    if "all" in items:
        return list(_CDB_EXPORT_CATEGORIES)
    selected = {item for item in items if item in _CDB_EXPORT_CATEGORIES}
    if not selected:
        return list(_CDB_EXPORT_CATEGORIES)
    return [cat for cat in _CDB_EXPORT_CATEGORIES if cat in selected]


def _normalize_preset(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name", "") or "").strip()
    preset_id = str(raw.get("id", "") or "").strip()
    if not name or len(name) > MAX_PRESET_NAME_LENGTH or not preset_id:
        return None
    preset_kind = str(raw.get("preset_kind", "download") or "download").strip().casefold()
    if preset_kind not in _PRESET_KINDS:
        preset_kind = "download"
    target_family = str(raw.get("target_family", "") or "").strip().casefold()
    if preset_kind == "cdb":
        target_family = "cdb"
    cdb_export_format = str(raw.get("cdb_export_format", "csv") or "csv").strip().casefold()
    if cdb_export_format not in _CDB_EXPORT_FORMATS:
        cdb_export_format = "csv"
    cdb_export_scope = str(raw.get("cdb_export_scope", "tier1") or "tier1").strip().casefold()
    if cdb_export_scope not in _CDB_EXPORT_SCOPES:
        cdb_export_scope = "tier1"
    result: dict[str, Any] = {
        "id": preset_id,
        "name": name,
        "label": name,
        "desc": str(raw.get("desc", "") or "User-saved download filter and conversion recipe."),
        "cdn": str(raw.get("cdn", "") or "custom"),
        "preset_type": "custom",
        "preset_kind": preset_kind,
        "target_family": target_family,
        "delta_scope": str(raw.get("delta_scope", "all") or "all"),
        "delta_include_media": bool(raw.get("delta_include_media", False)),
        # Older saved recipes predate CDN Path persistence and must retain the
        # historical all-roots behavior rather than silently narrowing scope.
        "cdn_path_filter": normalize_cdn_path_filter(raw.get("cdn_path_filter", "*")),
        "manifest_filter": str(raw.get("manifest_filter", "") or ""),
        "assetbundle_filter": str(raw.get("assetbundle_filter", "") or ""),
        "file_filter": str(raw.get("file_filter", "") or ""),
        "except_filter": str(raw.get("except_filter", "") or ""),
        "literal": bool(raw.get("literal", False)),
        "asset_content_profile": str(raw.get("asset_content_profile", "all") or "all"),
        "skip_unindexed_content_bundles": bool(raw.get("skip_unindexed_content_bundles", False)),
        "download_mode": str(raw.get("download_mode", DownloadMode.SKIP.value) or DownloadMode.SKIP.value),
        "enable_convert": bool(raw.get("enable_convert", False)),
        "convert_images": bool(raw.get("convert_images", True)),
        "convert_text": bool(raw.get("convert_text", True)),
        "convert_storydata": bool(raw.get("convert_storydata", True)),
        "convert_spine": bool(raw.get("convert_spine", False)),
        "convert_audio": bool(raw.get("convert_audio", False)),
        "convert_video": bool(raw.get("convert_video", False)),
        "flatten_extracted_output": bool(raw.get("flatten_extracted_output", False)),
        "prefix_extracted_filenames": bool(raw.get("prefix_extracted_filenames", False)),
        "cdb_decode_sqlite": bool(raw.get("cdb_decode_sqlite", False)),
        "cdb_export_nonstory": bool(raw.get("cdb_export_nonstory", False)),
        "cdb_export_categories": _normalize_cdb_categories(raw.get("cdb_export_categories")),
        "cdb_export_format": cdb_export_format,
        "cdb_export_scope": cdb_export_scope,
        "cdb_skip_signature": bool(raw.get("cdb_skip_signature", False)),
        "cdb_overwrite": bool(raw.get("cdb_overwrite", False)),
        "cdb_cert_path": str(raw.get("cdb_cert_path", "") or "").strip(),
        "cdb_tally_path": str(raw.get("cdb_tally_path", "") or "").strip(),
        "cdb_output_sqlite_path": str(raw.get("cdb_output_sqlite_path", "") or "").strip(),
        "cdb_export_dir": str(raw.get("cdb_export_dir", "") or "").strip(),
        "created_at": str(raw.get("created_at", "") or ""),
    }
    if result["download_mode"] not in {mode.value for mode in DownloadMode}:
        result["download_mode"] = DownloadMode.SKIP.value
    if result["cdn_path_filter"] is None:
        return None
    if result["delta_scope"] not in {"all", "event", "unit"}:
        result["delta_scope"] = "all"
    try:
        _validate_filters(result)
    except (ValueError, re.error):
        return None
    return result


def _read_presets_with_status(target: Path) -> tuple[list[Any] | None, str | None]:
    """Read and minimally validate user_presets.json without mutating malformed files."""
    if not target.exists():
        return [], None
    try:
        raw_text = target.read_text(encoding="utf-8")
        raw = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"Malformed user presets file {target.name}: {exc}"
    if not isinstance(raw, list):
        return None, f"Malformed user presets file {target.name}: root JSON value must be a list."
    return raw, None


def _normalize_preset_list(
    raw: list[Any],
    *,
    limit: int | None = MAX_USER_PRESETS,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    for item in raw:
        preset = _normalize_preset(item)
        if preset is None:
            continue
        name_key = preset["name"].casefold()
        if preset["id"] in seen_ids or name_key in seen_names:
            continue
        seen_ids.add(preset["id"])
        seen_names.add(name_key)
        results.append(preset)
        if limit is not None and len(results) >= limit:
            break
    return results


def _raw_item_id(item: Any) -> str:
    if not isinstance(item, dict):
        return ""
    return str(item.get("id", "") or "").strip()


def _backup_corrupt_presets_file(path: Path) -> Path | None:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = path.with_name(f"{path.name}.corrupt.{timestamp}.bak")
    counter = 1
    while backup.exists():
        backup = path.with_name(f"{path.name}.corrupt.{timestamp}.{counter}.bak")
        counter += 1
    try:
        backup.write_bytes(path.read_bytes())
        return backup
    except OSError:
        return None


def load_user_presets(path: Path | str | None = None) -> list[dict[str, Any]]:
    """Load bounded user-created download recipes; degrade read-only on corrupt files."""
    target = _preset_path(path)
    with _PRESET_LOCK:
        raw, warning = _read_presets_with_status(target)
        if warning is not None or raw is None:
            if warning:
                _LOGGER.warning("%s", warning)
            return []
        return _normalize_preset_list(raw, limit=MAX_USER_PRESETS)


def save_user_preset(
    name: str,
    recipe: dict[str, Any],
    path: Path | str | None = None,
    *,
    preset_id: str | None = None,
    reserved_names: Collection[str] = BUILTIN_PRESET_NAMES,
) -> dict[str, Any]:
    """Persist the current filter/handling/conversion choices as a reusable recipe.

    Preserves overflow (#101+) and unrecognized entries in ``user_presets.json``
    when mutating. Supports in-place updates for existing preset IDs while
    rejecting new-preset overflow beyond ``MAX_USER_PRESETS`` and collisions
    with built-in/reserved preset names.
    """
    cleaned_name = str(name or "").strip()
    if not cleaned_name or len(cleaned_name) > MAX_PRESET_NAME_LENGTH:
        raise ValueError(f"Preset name must contain 1-{MAX_PRESET_NAME_LENGTH} characters.")
    reserved_keys = {
        str(label or "").strip().casefold()
        for label in reserved_names
        if str(label or "").strip()
    }
    if cleaned_name.casefold() in reserved_keys:
        raise ValueError(f"Preset name '{cleaned_name}' is reserved for a built-in preset.")

    explicit_id = str(preset_id or "").strip()
    recipe_id = str(recipe.get("id", "") or "").strip() if isinstance(recipe, dict) else ""

    target = _preset_path(path)
    with _preset_transaction_lock(target):
        raw_list, warning = _read_presets_with_status(target)
        if warning is not None or raw_list is None:
            backup = _backup_corrupt_presets_file(target)
            backup_note = f" Backup preserved at {backup}." if backup is not None else ""
            raise PresetStoreError(
                f"Refusing to overwrite corrupt {target.name}: {warning or 'unreadable'}.{backup_note}"
            )

        update_index: int | None = None
        candidate_update_id = explicit_id or recipe_id
        if candidate_update_id:
            for idx, item in enumerate(raw_list):
                if _raw_item_id(item) == candidate_update_id:
                    update_index = idx
                    break

        effective_id = (
            candidate_update_id
            if update_index is not None
            else (explicit_id or uuid.uuid4().hex)
        )
        raw = dict(recipe)
        raw.update(
            {
                "id": effective_id,
                "name": cleaned_name,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        )
        preset = _normalize_preset(raw)
        if preset is None:
            raise ValueError("The preset contains invalid filters or settings.")

        all_valid = _normalize_preset_list(raw_list, limit=None)
        if any(
            item["name"].casefold() == cleaned_name.casefold()
            and (update_index is None or item["id"] != effective_id)
            for item in all_valid
        ):
            raise ValueError(f"A saved preset named '{cleaned_name}' already exists.")

        updated_raw = list(raw_list)
        if update_index is not None:
            updated_raw[update_index] = preset
        else:
            if len(all_valid) >= MAX_USER_PRESETS:
                raise ValueError(f"You can save up to {MAX_USER_PRESETS} user presets.")
            updated_raw.append(preset)
        _write_presets(target, updated_raw)
    return preset


def delete_user_preset(
    preset_id: str,
    path: Path | str | None = None,
) -> bool:
    """Delete one named recipe by stable ID without truncating #101+ or unknown entries."""
    target_id = str(preset_id or "").strip()
    if not target_id:
        return False
    target = _preset_path(path)
    with _preset_transaction_lock(target):
        raw_list, warning = _read_presets_with_status(target)
        if warning is not None or raw_list is None:
            backup = _backup_corrupt_presets_file(target)
            backup_note = f" Backup preserved at {backup}." if backup is not None else ""
            raise PresetStoreError(
                f"Refusing to mutate corrupt {target.name}: {warning or 'unreadable'}.{backup_note}"
            )
        remaining = [item for item in raw_list if _raw_item_id(item) != target_id]
        if len(remaining) == len(raw_list):
            return False
        _write_presets(target, remaining)
    return True


def _write_presets(path: Path, presets: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{threading.get_ident()}.tmp")
    try:
        temporary.write_text(
            json.dumps(presets, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        replace_file_with_retry(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


__all__ = [
    "BUILTIN_PRESET_NAMES",
    "DEFAULT_LOCK_TIMEOUT_SECONDS",
    "MAX_USER_PRESETS",
    "PresetStoreError",
    "delete_user_preset",
    "load_user_presets",
    "normalize_cdn_path_filter",
    "save_user_preset",
]
