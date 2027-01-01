from __future__ import annotations

import csv
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, TextIO


# Covers Hiragana, Katakana, common CJK ideographs, compatibility ideographs,
# supplementary CJK ideographs, and half-width Katakana.
_JAPANESE_TEXT_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
    r"\uf900-\ufaff\U00020000-\U0002fa1f\uff66-\uff9d]"
)
JAPANESE_TEXT_GLOB = (
    "*[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
    "\uf900-\ufaff\U00020000-\U0002fa1f\uff66-\uff9d]*"
)

_CONTEXT_KEYS = frozenset(
    {
        "id",
        "unit_id",
        "target_unit_id",
        "skill_id",
        "action_id",
        "enemy_id",
        "comment_id",
        "voice_id",
        "story_id",
        "still_id",
        "bg_id",
        "prefab_id",
        "prefab_id_battle",
        "group_id",
        "group_unit_id",
        "event_id",
        "quest_id",
        "area_id",
        "equip_id",
        "item_id",
        "boss_id",
        "mission_id",
        "time",
        "trigger",
        "slot",
        "action_type",
        "use_type",
        "face_id",
        "name",
        "unit_name",
        "skill_name",
        "title",
        "sub_title",
        "description",
        "comment",
        "message",
        "text",
        "level_up_disp",
    }
)


def _is_context_field(name: str) -> bool:
    key = name.casefold()
    return (
        key in _CONTEXT_KEYS
        or key.endswith("_id")
        or key.endswith(("_en", "_english", "_en_us", "_en_gb"))
    )


def build_translation_context(
    values: Mapping[str, Any],
    *,
    excluded_fields: Iterable[str] = (),
) -> dict[str, Any]:
    """Keep only compact IDs and non-Japanese label/English counterpart fields."""
    excluded = {name.casefold() for name in excluded_fields}
    context: dict[str, Any] = {}
    for name, value in values.items():
        key = str(name).casefold()
        if key in excluded or not _is_context_field(key):
            continue
        if value is None or isinstance(value, (Mapping, list, tuple, bytes, bytearray)):
            continue
        if isinstance(value, str) and contains_japanese_text(value):
            continue
        context[str(name)] = value
    return context


def contains_japanese_text(value: Any) -> bool:
    """Return whether a value contains at least one Japanese/CJK character."""
    return isinstance(value, str) and bool(_JAPANESE_TEXT_RE.search(value))


def build_translation_entry(
    *,
    source_table: str,
    record_key: str,
    field_path: str,
    source_text: str,
    title: str = "",
    context: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a stable, translation-ready entry with source provenance."""
    # Identity follows the source location, not its mutable text. When a
    # source string changes, the existing translation entry can then be updated
    # in place while preserving translator work and recording the previous text.
    identity = "|".join((source_table, record_key, field_path))
    entry_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return {
        "entry_id": entry_id,
        "source_language": "ja",
        "target_language": "",
        "source_table": source_table,
        "record_key": record_key,
        "record_title": title,
        "field_path": field_path,
        "source_text": source_text,
        "translation": "",
        "context": dict(context or {}),
    }


def _source_table_for_path(result_table: str, field_path: str) -> str:
    """Resolve nested Unit Skills fields to their actual originating table."""
    if result_table != "unit_skill_data → skill_data → skill_action":
        return result_table
    if field_path.startswith("unit_data."):
        return "unit_data"
    if field_path.startswith(("base_skill_data.", "active_skill_data.")):
        return "skill_data"
    if field_path.startswith("skill_action_records["):
        return "skill_action"
    if field_path.startswith("unit_skill_data_rf"):
        return "unit_skill_data_rf"
    return result_table


def extract_translation_entries(
    results: Iterable[Any],
) -> list[dict[str, Any]]:
    """Flatten Japanese strings from the original DB values in metadata results.

    Derived display annotations are intentionally excluded because they often
    repeat fields already present in the underlying database records.
    """
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()

    for result in results:
        source_table = str(getattr(result, "table_name", "") or "")
        record_key = str(getattr(result, "key", "") or "")
        title = str(getattr(result, "title", "") or "")
        values = getattr(result, "values", {}) or {}

        def walk(
            value: Any,
            path: str,
            context: dict[str, Any],
        ) -> None:
            if isinstance(value, Mapping):
                local_context = dict(context)
                local_context.update(build_translation_context(value))
                for key, item in value.items():
                    child_path = f"{path}.{key}" if path else str(key)
                    walk(item, child_path, local_context)
                return

            if isinstance(value, (list, tuple)):
                for index, item in enumerate(value):
                    walk(item, f"{path}[{index}]", context)
                return

            if not contains_japanese_text(value):
                return

            resolved_table = _source_table_for_path(source_table, path)
            entry_context = dict(context)
            resolved_record_key = record_key
            field_path = path
            if resolved_table != source_table:
                entry_context["metadata_search_table"] = source_table
                entry_context["metadata_search_record_key"] = record_key
                entry_context["metadata_search_field_path"] = path
                field_path = path.rsplit(".", 1)[-1]
                primary_keys = {
                    "unit_data": ("unit_id",),
                    "skill_data": ("skill_id",),
                    "skill_action": ("action_id",),
                    "unit_skill_data_rf": ("id", "skill_id"),
                }
                for key_name in primary_keys.get(resolved_table, ()):
                    if entry_context.get(key_name) not in (None, "", 0, "0"):
                        resolved_record_key = f"{key_name}={entry_context[key_name]}"
                        break
            entry = build_translation_entry(
                source_table=resolved_table,
                record_key=resolved_record_key,
                field_path=field_path,
                source_text=value,
                title=title,
                context=entry_context,
            )
            if entry["entry_id"] not in seen:
                seen.add(entry["entry_id"])
                entries.append(entry)

        if isinstance(values, Mapping):
            walk(values, "", {})

    return entries


# Spreadsheet formula markers and unsafe control prefixes must be treated as text.
# Full-width forms matter for locales where those characters can be interpreted
# as formula operators by spreadsheet applications.
_SPREADSHEET_FORMULA_PREFIX_RE = re.compile(
    r"^[\s\x00-\x20\uFEFF\u200b-\u200f\u202a-\u202e\u2060-\u2069]*(?:[=+\-@＝＋－＠]|\t|\r|\n|\x00)"
)


def spreadsheet_safe_cell(value: Any) -> Any:
    """Prefix formula/control-like string cells for CSV/TSV without mutating JSON data."""
    if isinstance(value, str) and _SPREADSHEET_FORMULA_PREFIX_RE.match(value):
        return "'" + value
    return value


_spreadsheet_safe_cell = spreadsheet_safe_cell


TRANSLATION_TABLE_FIELDS = (
    "entry_id",
    "source_language",
    "target_language",
    "source_table",
    "record_key",
    "record_title",
    "field_path",
    "source_text",
    "translation",
    "context_json",
)


def write_translation_entries_table(
    entries: Iterable[Mapping[str, Any]],
    stream: TextIO,
    *,
    delimiter: str = ",",
) -> int:
    """Write translation entries as a spreadsheet-friendly CSV or TSV table.

    Nested context is preserved as compact, Unicode JSON in the context_json
    column. The caller owns the stream and should open it with newline="".
    """
    if delimiter not in {",", "\t"}:
        raise ValueError("Translation table delimiter must be a comma or tab.")

    writer = csv.DictWriter(
        stream,
        fieldnames=TRANSLATION_TABLE_FIELDS,
        delimiter=delimiter,
        lineterminator="\n",
        extrasaction="ignore",
    )
    writer.writeheader()
    count = 0
    for entry in entries:
        row = {
            field: _spreadsheet_safe_cell(entry.get(field, ""))
            for field in TRANSLATION_TABLE_FIELDS
            if field != "context_json"
        }
        context = entry.get("context") or {}
        row["context_json"] = json.dumps(
            context,
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )
        writer.writerow(row)
        count += 1
    return count


_GAME_DIRS = frozenset({"princessconnectredive_data", "priconner_data"})
_GAME_MARKERS = (
    "UnityPlayer.dll",
    "GameAssembly.dll",
    "PrincessConnectReDive_Data",
    "priconner_data",
)


def _is_redirect(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = getattr(info, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _is_game_dir(path: Path) -> bool:
    if path.name.casefold() in _GAME_DIRS:
        return True
    try:
        if path.is_dir():
            return any(os.path.lexists(path / marker) for marker in _GAME_MARKERS)
    except OSError:
        return False
    return False


def validate_export_destination(
    destination: Path | str, *, overwrite: bool, label: str = "Output"
) -> Path:
    raw = os.fspath(destination) if isinstance(destination, Path) else str(destination or "")
    if not raw or not raw.strip() or "\x00" in raw:
        raise ValueError(f"{label} path is empty or contains a NUL byte.")
    expanded = Path(raw).expanduser()
    if ".." in expanded.parts:
        raise ValueError(f"Parent traversal ('..') is not allowed in output path: {raw!r}")
    dest = expanded.absolute()
    for ancestor in (*reversed(dest.parents), dest):
        if _is_redirect(ancestor):
            raise ValueError(f"Refusing symlink or reparse point destination: {ancestor}")
        if _is_game_dir(ancestor):
            raise ValueError(f"Refusing export inside a game directory: {ancestor}")
    if os.path.lexists(dest):
        if dest.is_dir():
            raise IsADirectoryError(f"Output path is a directory: {dest}")
        if not overwrite:
            raise FileExistsError(f"Output file already exists: {dest}")
    return dest


def commit_staged_export_file(tmp_path: Path, dest: Path, *, overwrite: bool) -> None:
    """Promote a sibling stage. Exclusive copy reserves the name before streaming."""
    if overwrite:
        validate_export_destination(dest, overwrite=True)
        os.replace(tmp_path, dest)
        return
    if os.name == "nt":
        os.rename(tmp_path, dest)
        return
    try:
        os.link(tmp_path, dest)
    except FileExistsError:
        raise
    except OSError as exc:
        if exc.errno not in {
            errno.EPERM, errno.EXDEV, errno.EOPNOTSUPP,
            errno.ENOSYS, errno.ENOTSUP, errno.EINVAL,
        }:
            raise
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        fd = os.open(dest, flags, 0o600)
        try:
            with os.fdopen(fd, "wb") as target, tmp_path.open("rb") as source:
                shutil.copyfileobj(source, target, length=1024 * 1024)
                target.flush()
                os.fsync(target.fileno())
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
    tmp_path.unlink(missing_ok=True)


def write_translation_entries_jsonl(
    entries: Iterable[Mapping[str, Any]],
    destination: Path | str,
    *,
    overwrite: bool = False,
) -> int:
    """Stream translation entries atomically as UTF-8 newline-delimited JSONL.

    Pure-stdlib implementation: validates raw parent traversal, symlinks/reparse
    points, and game directories before creating parent folders or staging, and
    enforces atomic no-clobber promotion when ``overwrite=False``.
    """
    dest = validate_export_destination(destination, overwrite=overwrite, label="JSONL output")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if _is_redirect(dest.parent) or _is_game_dir(dest.parent):
        raise ValueError(f"Refusing linked or game parent directory: {dest.parent}")

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dest.name}.", suffix=".tmp", dir=dest.parent
    )
    tmp_path = Path(tmp_name)
    count = 0
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            for entry in entries:
                line = json.dumps(
                    dict(entry),
                    ensure_ascii=False,
                    separators=(",", ":"),
                    default=str,
                )
                stream.write(line + "\n")
                count += 1
            stream.flush()
            os.fsync(stream.fileno())

        commit_staged_export_file(tmp_path, dest, overwrite=overwrite)
        return count
    finally:
        tmp_path.unlink(missing_ok=True)


__all__ = [
    "JAPANESE_TEXT_GLOB",
    "build_translation_context",
    "build_translation_entry",
    "contains_japanese_text",
    "extract_translation_entries",
    "spreadsheet_safe_cell",
    "validate_export_destination",
    "commit_staged_export_file",
    "TRANSLATION_TABLE_FIELDS",
    "write_translation_entries_jsonl",
    "write_translation_entries_table",
]
