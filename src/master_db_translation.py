from __future__ import annotations

import hashlib
import itertools
import json
import os
import re
import stat
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import Any

from .mdb import MDB
from .metadata_catalog import CATEGORY_TABLES, MetadataCatalog
from .translation_export import (
    build_translation_context,
    build_translation_entry,
    contains_japanese_text,
    validate_export_destination,
    write_translation_entries_jsonl,
)

_SLOT = re.compile(
    r"(?:union_burst|sp_union_burst|main_skill_\d+|ex_skill_\d+|sp_skill_\d+|"
    r"main_skill_evolution_\d+|ex_skill_evolution_\d+|union_burst_evolution|"
    r"main_skill_revolution_\d+|sp_skill_evolution_\d+|sp_skill_revolution_\d+)$"
)
_ACTION = re.compile(r"(?:depend_)?action_\d+$")


def _columns(catalog: MetadataCatalog, table: str) -> list[str]:
    return [item["name"] for item in catalog._columns(table)]


def _id_from_key(key: str, field: str) -> int | None:
    match = re.search(
        rf"(?:^|[;,\s]){re.escape(field)}\s*=\s*(\d+)(?:$|[;,\s])",
        str(key or ""),
    )
    return int(match.group(1)) if match else None


def _positive_id(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number > 0 else None


def _skill_links(catalog: MetadataCatalog):
    """Build relationships only from explicit Unit/slot/skill/action DB columns."""
    tables = catalog._table_names()
    required = {"unit_data", "unit_skill_data", "skill_data"}
    if not required.issubset(tables):
        return {}, {}, {}, {}, {}

    db = catalog.database
    units: dict[int, dict[str, Any]] = {}
    name_columns = [
        name for name in ("unit_name", "unit_name_jp", "kana")
        if name in set(_columns(catalog, "unit_data"))
    ]
    unit_select = ["unit_id", *name_columns]
    for row in db.fetchall(
        "SELECT " + ", ".join(f'"{name}"' for name in unit_select)
        + ' FROM "unit_data" WHERE "unit_id" IS NOT NULL'
    ):
        unit_id = _positive_id(row[0])
        if unit_id is not None:
            units[unit_id] = dict(zip(unit_select, row))

    slots = [
        name for name in _columns(catalog, "unit_skill_data")
        if _SLOT.fullmatch(name)
    ]
    skill_to_units: dict[int, list[dict[str, Any]]] = {}
    if slots:
        selected = ["unit_id", *slots]
        rows = db.fetchall(
            "SELECT " + ", ".join(f'"{name}"' for name in selected)
            + ' FROM "unit_skill_data" WHERE "unit_id" IS NOT NULL'
        )
        for row in rows:
            unit_id = _positive_id(row[0])
            if unit_id is None:
                continue
            unit = units.get(unit_id, {})
            for index, slot in enumerate(slots, start=1):
                skill_id = _positive_id(row[index])
                if skill_id is None:
                    continue
                link = {
                    "unit_id": unit_id,
                    "unit_name": unit.get("unit_name"),
                    "unit_name_jp": unit.get("unit_name_jp"),
                    "skill_slot": slot,
                }
                links = skill_to_units.setdefault(skill_id, [])
                if not any(
                    item["unit_id"] == unit_id and item["skill_slot"] == slot
                    for item in links
                ):
                    links.append(link)

    replacements: dict[int, list[dict[str, Any]]] = {}
    if "unit_skill_data_rf" in tables:
        rf_cols = set(_columns(catalog, "unit_skill_data_rf"))
        if {"skill_id", "rf_skill_id"}.issubset(rf_cols):
            rf_select = [
                name for name in ("skill_id", "rf_skill_id", "min_lv", "max_lv")
                if name in rf_cols
            ]
            for row in db.fetchall(
                "SELECT " + ", ".join(f'"{name}"' for name in rf_select)
                + ' FROM "unit_skill_data_rf"'
            ):
                item = dict(zip(rf_select, row))
                base = _positive_id(item.get("skill_id"))
                replacement = _positive_id(item.get("rf_skill_id"))
                if base is None or replacement is None:
                    continue
                rule = {
                    "base_skill_id": base,
                    "replacement_skill_id": replacement,
                    "min_skill_level": item.get("min_lv"),
                    "max_skill_level": item.get("max_lv"),
                }
                replacements.setdefault(base, []).append(rule)
                for link in skill_to_units.get(base, ()):
                    replacement_link = {
                        **link,
                        "replacement_for_skill_id": base,
                        "min_skill_level": item.get("min_lv"),
                        "max_skill_level": item.get("max_lv"),
                    }
                    links = skill_to_units.setdefault(replacement, [])
                    if not any(
                        existing.get("unit_id") == replacement_link["unit_id"]
                        and existing.get("skill_slot") == replacement_link["skill_slot"]
                        and existing.get("replacement_for_skill_id") == base
                        for existing in links
                    ):
                        links.append(replacement_link)

    skill_cols = set(_columns(catalog, "skill_data"))
    action_columns = sorted(
        (name for name in skill_cols if _ACTION.fullmatch(name)),
        key=lambda name: (
            int(name.rsplit("_", 1)[-1]),
            name.startswith("depend_"),
        ),
    )
    info_columns = [
        name for name in ("skill_id", "name", "name_jp")
        if name in skill_cols
    ] + [name for name in action_columns if name not in {"skill_id", "name", "name_jp"}]
    action_to_skills: dict[int, list[int]] = {}
    skill_to_actions: dict[int, list[int]] = {}
    skill_info: dict[int, dict[str, Any]] = {}
    if "skill_id" in info_columns:
        for row in db.fetchall(
            "SELECT " + ", ".join(f'"{name}"' for name in info_columns)
            + ' FROM "skill_data" WHERE "skill_id" IS NOT NULL'
        ):
            values = dict(zip(info_columns, row))
            skill_id = _positive_id(values.get("skill_id"))
            if skill_id is None:
                continue
            skill_info[skill_id] = {
                name: values[name]
                for name in ("name", "name_jp")
                if values.get(name) not in (None, "")
            }
            for column in action_columns:
                action_id = _positive_id(values.get(column))
                if action_id is not None:
                    skill_ids = action_to_skills.setdefault(action_id, [])
                    if skill_id not in skill_ids:
                        skill_ids.append(skill_id)
                    referenced = skill_to_actions.setdefault(skill_id, [])
                    if action_id not in referenced:
                        referenced.append(action_id)

    return skill_to_units, action_to_skills, skill_info, replacements, skill_to_actions


def _enemy_parameter_matches(
    catalog: MetadataCatalog,
) -> tuple[dict[int, list[dict[str, Any]]], bool]:
    """Resolve override IDs only by exact enemy_parameter.enemy_id equality."""
    tables = catalog._table_names()
    if not {"enemy_comment_override", "enemy_parameter"}.issubset(tables):
        return {}, False
    if "enemy_id" not in set(_columns(catalog, "enemy_comment_override")):
        return {}, False
    parameter_columns = set(_columns(catalog, "enemy_parameter"))
    if "enemy_id" not in parameter_columns:
        return {}, False
    ids = sorted({
        value
        for row in catalog.database.fetchall(
            'SELECT DISTINCT "enemy_id" FROM "enemy_comment_override" '
            'WHERE "enemy_id" IS NOT NULL'
        )
        if (value := _positive_id(row[0])) is not None
    })
    selected_exprs: list[tuple[str, str]] = []
    for name in ("enemy_id", "unit_id", "name", "level"):
        if name in parameter_columns:
            selected_exprs.append((name, f'"{name}"'))
        elif name == "name" and "name_jp" in parameter_columns:
            selected_exprs.append(("name", '"name_jp" AS "name"'))
    selected = [name for name, _ in selected_exprs]
    select_sql = ", ".join(expr for _, expr in selected_exprs)
    matches: dict[int, list[dict[str, Any]]] = {}
    for offset in range(0, len(ids), 400):
        chunk = ids[offset : offset + 400]
        placeholders = ", ".join("?" for _ in chunk)
        for row in catalog.database.fetchall(
            f"SELECT {select_sql}"
            f' FROM "enemy_parameter" WHERE "enemy_id" IN ({placeholders})',
            tuple(chunk),
        ):
            values = dict(zip(selected, row))
            enemy_id = _positive_id(values.get("enemy_id"))
            if enemy_id is not None:
                matches.setdefault(enemy_id, []).append(values)
    return matches, True


def _category_tables(
    catalog: MetadataCatalog, category: str
) -> tuple[str, ...] | None:
    if category == "All Japanese text":
        return None
    if category == "Specific Unit (ID)":
        raise ValueError(
            "Specific Unit (ID) is a relationship-based view, not a table category. "
            "Choose a Unit, run the search, then use Export Translation Entries."
        )
    if category == "Detected comment/text fields":
        configured = tuple(dict.fromkeys(
            str(item["table_name"])
            for item in catalog.comment_field_inventory(limit=10000)
            if item.get("table_name")
        ))
    else:
        tables = CATEGORY_TABLES.get(category)
        if tables is None:
            raise ValueError(f"Unknown Master DB translation category: {category}")
        configured = tuple(dict.fromkeys(str(name) for name in tables))

    available = catalog._table_names()
    selected = tuple(name for name in configured if name in available)
    if not selected:
        raise ValueError(
            f"No tables for category '{category}' exist in the active Master DB."
        )
    return selected


def iter_category_translation_entries(
    catalog: MetadataCatalog,
    category: str,
    *,
    limit: int | None = None,
    batch_size: int = 500,
) -> Iterator[dict[str, Any]]:
    """Stream the complete Japanese text corpus for one category.

    This bypasses the GUI's 250-result search window. DB text remains a distinct
    corpus from Japanese strings extracted from local Unity AssetBundles.
    """
    table_names = _category_tables(catalog, category)
    skill_data = _skill_links(catalog) if category == "Unit skills" else ({}, {}, {}, {}, {})
    enemy_matches, enemy_lookup_available = (
        _enemy_parameter_matches(catalog)
        if category == "Monster descriptions"
        else ({}, False)
    )
    iterator = catalog.iter_japanese_text_entries(
        limit=limit, batch_size=batch_size, table_names=table_names
    )
    try:
        for original in iterator:
            entry = dict(original)
            context = dict(entry.get("context") or {})
            source_table = entry.get("source_table")

            if category == "Unit skills":
                skill_to_units, action_to_skills, skill_info, replacements, skill_to_actions = skill_data
                if source_table == "skill_data":
                    skill_id = _id_from_key(entry.get("record_key", ""), "skill_id")
                    if skill_id is not None:
                        context["linked_unit_slots"] = skill_to_units.get(skill_id, [])
                        context["referenced_action_ids"] = skill_to_actions.get(
                            skill_id, []
                        )
                        context["level_replacement_rules"] = replacements.get(
                            skill_id, []
                        )
                elif source_table == "skill_action":
                    action_id = _id_from_key(entry.get("record_key", ""), "action_id")
                    if action_id is not None:
                        skill_ids = action_to_skills.get(action_id, [])
                        context["linked_skill_ids"] = skill_ids
                        context["linked_skills"] = [
                            {"skill_id": skill_id, **skill_info.get(skill_id, {})}
                            for skill_id in skill_ids
                        ]
                        links: list[dict[str, Any]] = []
                        seen: set[tuple[Any, ...]] = set()
                        for skill_id in skill_ids:
                            for link in skill_to_units.get(skill_id, ()):
                                identity = (
                                    link.get("unit_id"),
                                    link.get("skill_slot"),
                                    link.get("replacement_for_skill_id"),
                                )
                                if identity not in seen:
                                    seen.add(identity)
                                    links.append(link)
                        context["linked_unit_slots"] = links

            if category == "Monster descriptions" and source_table == "enemy_comment_override":
                enemy_id = _id_from_key(entry.get("record_key", ""), "enemy_id")
                matches = enemy_matches.get(enemy_id, []) if enemy_id is not None else []
                context["enemy_parameter_relationship"] = {
                    "status": "matched" if matches else (
                        "no_exact_match" if enemy_lookup_available else "source_unavailable"
                    ),
                    "join": "enemy_comment_override.enemy_id = enemy_parameter.enemy_id",
                    "matches": matches,
                }

            entry["context"] = context
            yield entry
    finally:
        iterator.close()


__all__ = [
    "UnitExportCancelled",
    "UnitJsonlExportReport",
    "export_unit_translation_jsonl",
    "iter_category_translation_entries",
    "iter_unit_translation_entries",
]


_UNIT_ACTION_COL_RE = re.compile(r"^action_(\d+)$")
_UNIT_IN_CHUNK_SIZE = 400
_UNIT_BATCH_SIZE = 500


class UnitExportCancelled(RuntimeError):
    """Raised when a streaming per-Unit JSONL corpus export is cancelled."""


@dataclass(frozen=True)
class UnitJsonlExportReport:
    unit_id: int
    unit_name: str
    db_path: Path
    output_path: Path
    entry_count: int
    tables_matched: tuple[str, ...]
    db_truth_version: str = ""
    db_source: str = ""
    warnings: tuple[str, ...] = ()


def _check_unit_cancel(cancel_event: Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise UnitExportCancelled("Per-unit JSONL export cancelled.")


def _validate_unit_id(unit_id: Any) -> int:
    if isinstance(unit_id, bool) or not isinstance(unit_id, int) or unit_id <= 0:
        raise ValueError(f"Unit ID must be a positive integer, got: {unit_id!r}")
    return unit_id


def _is_db_redirect(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = getattr(info, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _validate_readonly_db_path(db_path: Path | str) -> Path:
    raw = os.fspath(db_path) if isinstance(db_path, Path) else str(db_path or "")
    if not raw or not raw.strip() or "\x00" in raw:
        raise ValueError("Master DB path is empty or contains a NUL byte.")
    expanded = Path(raw).expanduser()
    path = expanded if expanded.is_absolute() else Path.cwd() / expanded
    for ancestor in (*reversed(path.parents), path):
        if _is_db_redirect(ancestor):
            raise ValueError(f"Refusing symlink or reparse point database path: {ancestor}")
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Master DB file not found: {path}") from exc
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Master DB path is not a regular file: {path}")
    return path


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _is_blob_col(col_info: Mapping[str, Any]) -> bool:
    return "BLOB" in str(col_info.get("type") or "").upper()


def _is_text_like_col(col_info: Mapping[str, Any]) -> bool:
    declared = str(col_info.get("type") or "").upper()
    if "BLOB" in declared:
        return False
    if not declared:
        return True
    return any(tok in declared for tok in ("TEXT", "CHAR", "CLOB", "STR"))


def _pk_columns(columns: Sequence[Mapping[str, Any]]) -> list[str]:
    ordered = sorted(
        (col for col in columns if int(col.get("primary_key_order", 0)) > 0),
        key=lambda col: int(col.get("primary_key_order", 0)),
    )
    return [str(col["name"]) for col in ordered]


def _order_by_clause(
    pk_cols: Sequence[str], col_names: Sequence[str], rowid_alias: str | None = None
) -> str:
    if pk_cols:
        return " ORDER BY " + ", ".join(_quote_ident(name) for name in pk_cols)
    if rowid_alias:
        return f" ORDER BY {_quote_ident(rowid_alias)}"
    if "id" in col_names:
        return ' ORDER BY "id"'
    if col_names:
        return f" ORDER BY {_quote_ident(col_names[0])}"
    return ""


def _key_component(value: Any) -> str:
    if value is None:
        return "null:"
    if isinstance(value, bool):
        return f"bool:{int(value)}"
    if isinstance(value, int):
        return f"i:{value}"
    if isinstance(value, float):
        return f"f:{value.hex()}"
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"b:{len(value)}:{hashlib.sha256(value).hexdigest()}"
    return "s:" + str(value).translate(str.maketrans({
        "%": "%25", ",": "%2C", "=": "%3D", ":": "%3A", "|": "%7C",
    }))


def _build_record_key(
    pk_cols: Sequence[str],
    row_dict: Mapping[str, Any],
    *,
    rowid: Any = None,
) -> str:
    if pk_cols:
        if all(type(row_dict[col]) is int for col in pk_cols):
            return ",".join(f"{col}={row_dict[col]}" for col in pk_cols)
        key = ",".join(f"{col}={_key_component(row_dict[col])}" for col in pk_cols)
        if rowid is not None and any(row_dict[col] is None for col in pk_cols):
            key += f",rowid={rowid}"
        return key
    if rowid is not None:
        return f"rowid={rowid}"
    if row_dict.get("id") is not None:
        return _build_record_key(("id",), row_dict)
    digest = hashlib.sha256(
        json.dumps(
            dict(row_dict), ensure_ascii=False, separators=(",", ":"), default=str
        ).encode("utf-8")
    ).hexdigest()[:16]
    return f"row_sha256={digest}"


def _build_row_title(
    table_name: str,
    row_dict: Mapping[str, Any],
    unit_name: str,
    record_key: str,
) -> str:
    for field in ("unit_name", "name", "title", "sub_title", "unlock_story_name"):
        val = row_dict.get(field)
        if isinstance(val, str) and val.strip():
            return val.strip()
    if unit_name:
        return f"{unit_name} ({table_name})"
    return f"{table_name}:{record_key}"


def _emit_table_rows(
    *,
    catalog: MetadataCatalog,
    available_tables: set[str],
    table_name: str,
    where_sql: str,
    params: Sequence[Any],
    unit_id: int,
    unit_name: str,
    db_truth_version: str,
    db_source: str,
    seen_entry_ids: set[str],
    cancel_event: Event | None,
    extra_context_fn: Any = None,
) -> Iterator[dict[str, Any]]:
    _check_unit_cancel(cancel_event)
    if table_name not in available_tables:
        return
    col_infos = catalog._columns(table_name, available_tables)
    non_blob_cols = [col for col in col_infos if not _is_blob_col(col)]
    if not non_blob_cols:
        return
    col_names = [str(col["name"]) for col in non_blob_cols]
    pk_cols = _pk_columns(col_infos)
    extra_pk_cols = [name for name in pk_cols if name not in col_names]
    selected = col_names + extra_pk_cols
    rowid_alias = None
    # SQLite permits repeated NULLs even in some declared primary keys.
    if not pk_cols or any(
        col["name"] in pk_cols and not col.get("not_null") for col in col_infos
    ):
        schema = catalog.database.fetchall(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table_name,)
        )
        if schema and not re.search(r"\bWITHOUT\s+ROWID\b", schema[0][0] or "", re.IGNORECASE):
            names = {str(col["name"]).casefold() for col in col_infos}
            rowid_alias = next(
                (name for name in ("_rowid_", "rowid", "oid") if name not in names), None
            )
    if rowid_alias:
        selected.append(rowid_alias)
    select_sql = ", ".join(_quote_ident(name) for name in selected)
    order_sql = _order_by_clause(pk_cols, col_names, rowid_alias)
    query = (
        f"SELECT {select_sql} FROM {_quote_ident(table_name)}"
        f" WHERE {where_sql}{order_sql}"
    )

    batches = catalog.database.iter_batches(
        query, tuple(params), batch_size=_UNIT_BATCH_SIZE
    )
    try:
        for batch in batches:
            _check_unit_cancel(cancel_event)
            for row in batch:
                pk_row_dict = dict(zip(selected, row))
                display_dict = {
                    name: pk_row_dict[name] for name in col_names
                    if not isinstance(pk_row_dict[name], (bytes, bytearray, memoryview))
                }
                rid = pk_row_dict[rowid_alias] if rowid_alias else None
                record_key = _build_record_key(pk_cols, pk_row_dict, rowid=rid)
                title = _build_row_title(table_name, display_dict, unit_name, record_key)
                extra_ctx = (
                    extra_context_fn(display_dict) if callable(extra_context_fn) else None
                )
                for col_name in col_names:
                    value = display_dict.get(col_name)
                    if not isinstance(value, str) or not contains_japanese_text(value):
                        continue
                    context = build_translation_context(
                        display_dict, excluded_fields=(col_name,)
                    )
                    context["unit_id"] = unit_id
                    if unit_name:
                        context["unit_name"] = unit_name
                    if db_truth_version:
                        context["db_truth_version"] = db_truth_version
                    if db_source:
                        context["db_source"] = db_source
                    if extra_ctx:
                        context.update(extra_ctx)
                    entry = build_translation_entry(
                        source_table=table_name,
                        record_key=record_key,
                        field_path=col_name,
                        source_text=value,
                        title=title,
                        context=context,
                    )
                    if entry["entry_id"] in seen_entry_ids:
                        continue
                    seen_entry_ids.add(entry["entry_id"])
                    entry["schema_version"] = 1
                    entry["unit_id"] = unit_id
                    yield entry
    finally:
        batches.close()


def _emit_chunked_id_rows(
    *,
    catalog: MetadataCatalog,
    available_tables: set[str],
    table_name: str,
    id_column: str,
    ids: Sequence[int],
    unit_id: int,
    unit_name: str,
    db_truth_version: str,
    db_source: str,
    seen_entry_ids: set[str],
    cancel_event: Event | None,
    extra_context_fn: Any = None,
) -> Iterator[dict[str, Any]]:
    unique_ids = sorted(set(ids))
    if not unique_ids or table_name not in available_tables:
        return
    quoted_id = _quote_ident(id_column)
    for offset in range(0, len(unique_ids), _UNIT_IN_CHUNK_SIZE):
        _check_unit_cancel(cancel_event)
        chunk = unique_ids[offset : offset + _UNIT_IN_CHUNK_SIZE]
        placeholders = ", ".join("?" for _ in chunk)
        yield from _emit_table_rows(
            catalog=catalog,
            available_tables=available_tables,
            table_name=table_name,
            where_sql=f"{quoted_id} IN ({placeholders})",
            params=chunk,
            unit_id=unit_id,
            unit_name=unit_name,
            db_truth_version=db_truth_version,
            db_source=db_source,
            seen_entry_ids=seen_entry_ids,
            cancel_event=cancel_event,
            extra_context_fn=extra_context_fn,
        )


def _lookup_unit_name(
    catalog: MetadataCatalog,
    available_tables: set[str],
    unit_id: int,
) -> tuple[bool, str]:
    """Return ``(exists_in_unit_data, unit_name)`` without modifying the DB."""
    if "unit_data" not in available_tables:
        return False, ""
    col_names = [col["name"] for col in catalog._columns("unit_data", available_tables)]
    if "unit_id" not in col_names:
        return False, ""
    name_cols = [col for col in ("unit_name", "unit_name_jp", "kana") if col in col_names]
    select_cols = ["unit_id", *name_cols]
    select_sql = ", ".join(_quote_ident(col) for col in select_cols)
    rows = catalog.database.fetchall(
        f'SELECT {select_sql} FROM "unit_data" WHERE "unit_id" = ? LIMIT 1',
        (unit_id,),
    )
    if not rows:
        return False, ""
    record = dict(zip(select_cols, rows[0]))
    for col in name_cols:
        val = record.get(col)
        if isinstance(val, str) and val.strip():
            return True, val.strip()
    return True, ""


def iter_unit_translation_entries(
    db_or_catalog: MDB | MetadataCatalog,
    unit_id: int,
    *,
    db_truth_version: str = "",
    db_source: str = "",
    cancel_event: Event | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream every Japanese-bearing Master DB text cell linked to one exact ``unit_id``.

    Operates strictly read-only, bypasses GUI search caps, deduplicates by
    ``entry_id``, chunks ``IN (...)`` lookups at 400 IDs, and skips absent
    optional tables cleanly.
    """
    uid = _validate_unit_id(unit_id)
    _check_unit_cancel(cancel_event)
    catalog = (
        db_or_catalog
        if isinstance(db_or_catalog, MetadataCatalog)
        else MetadataCatalog(db_or_catalog)
    )
    available = catalog._table_names()
    _exists, unit_name = _lookup_unit_name(catalog, available, uid)
    seen_entry_ids: set[str] = set()

    common_kwargs = {
        "catalog": catalog,
        "available_tables": available,
        "unit_id": uid,
        "unit_name": unit_name,
        "db_truth_version": db_truth_version,
        "db_source": db_source,
        "seen_entry_ids": seen_entry_ids,
        "cancel_event": cancel_event,
    }

    # 1. unit_data
    if "unit_data" in available:
        ud_cols = {col["name"] for col in catalog._columns("unit_data", available)}
        if "unit_id" in ud_cols:
            yield from _emit_table_rows(
                table_name="unit_data",
                where_sql='"unit_id" = ?',
                params=(uid,),
                **common_kwargs,
            )

    # 2. unit_profile & optional unit_profile_display_override
    for profile_table in ("unit_profile", "unit_profile_display_override"):
        if profile_table in available:
            p_cols = {col["name"] for col in catalog._columns(profile_table, available)}
            if "unit_id" in p_cols:
                yield from _emit_table_rows(
                    table_name=profile_table,
                    where_sql='"unit_id" = ?',
                    params=(uid,),
                    **common_kwargs,
                )

    # 3. unit_comments
    if "unit_comments" in available:
        uc_cols = {col["name"] for col in catalog._columns("unit_comments", available)}
        if "unit_id" in uc_cols:
            yield from _emit_table_rows(
                table_name="unit_comments",
                where_sql='"unit_id" = ?',
                params=(uid,),
                **common_kwargs,
            )

    # 4. room_unit_comments (plural primary) or room_unit_comment (singular fallback)
    room_table = (
        "room_unit_comments"
        if "room_unit_comments" in available
        else ("room_unit_comment" if "room_unit_comment" in available else None)
    )
    if room_table is not None:
        r_cols = {col["name"] for col in catalog._columns(room_table, available)}
        if "unit_id" in r_cols:
            yield from _emit_table_rows(
                table_name=room_table,
                where_sql='"unit_id" = ?',
                params=(uid,),
                **common_kwargs,
            )

    # 5. Skill chain: unit_skill_data (+ unit_skill_data_rf) -> skill_data -> skill_action
    _check_unit_cancel(cancel_event)
    if "unit_skill_data" in available and "skill_data" in available:
        usd_cols = [col["name"] for col in catalog._columns("unit_skill_data", available)]
        slot_cols = [col for col in usd_cols if _SLOT.fullmatch(col)]
        if "unit_id" in usd_cols and slot_cols:
            select_slots = ", ".join(_quote_ident(col) for col in slot_cols)
            usd_rows = catalog.database.fetchall(
                f'SELECT {select_slots} FROM "unit_skill_data" WHERE "unit_id" = ?',
                (uid,),
            )
            base_skill_ids: list[int] = []
            skill_slots_map: dict[int, list[str]] = {}
            for row in usd_rows:
                for slot_name, raw_val in zip(slot_cols, row):
                    sid = _positive_id(raw_val)
                    if sid is None:
                        continue
                    if sid not in base_skill_ids:
                        base_skill_ids.append(sid)
                    slots_list = skill_slots_map.setdefault(sid, [])
                    if slot_name not in slots_list:
                        slots_list.append(slot_name)

            all_skill_ids = list(base_skill_ids)
            if "unit_skill_data_rf" in available and base_skill_ids:
                rf_cols = {
                    col["name"] for col in catalog._columns("unit_skill_data_rf", available)
                }
                if {"skill_id", "rf_skill_id"}.issubset(rf_cols):
                    for offset in range(0, len(base_skill_ids), _UNIT_IN_CHUNK_SIZE):
                        _check_unit_cancel(cancel_event)
                        chunk = base_skill_ids[offset : offset + _UNIT_IN_CHUNK_SIZE]
                        placeholders = ", ".join("?" for _ in chunk)
                        for base_raw, rf_raw in catalog.database.fetchall(
                            'SELECT "skill_id", "rf_skill_id" FROM "unit_skill_data_rf" '
                            f'WHERE "skill_id" IN ({placeholders})',
                            tuple(chunk),
                        ):
                            base_sid = _positive_id(base_raw)
                            rf_sid = _positive_id(rf_raw)
                            if base_sid is None or rf_sid is None:
                                continue
                            if rf_sid not in all_skill_ids:
                                all_skill_ids.append(rf_sid)
                            for slot_name in skill_slots_map.get(base_sid, ()):
                                rf_slot = f"{slot_name}_rf"
                                rf_slots = skill_slots_map.setdefault(rf_sid, [])
                                if rf_slot not in rf_slots:
                                    rf_slots.append(rf_slot)

            sd_cols = [col["name"] for col in catalog._columns("skill_data", available)]
            if all_skill_ids and "skill_id" in sd_cols:
                yield from _emit_chunked_id_rows(
                    table_name="skill_data",
                    id_column="skill_id",
                    ids=all_skill_ids,
                    extra_context_fn=lambda r: (
                        {"skill_slots": skill_slots_map.get(_positive_id(r.get("skill_id")), [])}
                        if _positive_id(r.get("skill_id")) in skill_slots_map
                        else None
                    ),
                    **common_kwargs,
                )

                action_cols = sorted(
                    (col for col in sd_cols if _UNIT_ACTION_COL_RE.fullmatch(col)),
                    key=lambda col: int(col.split("_", 1)[1]),
                )
                if "skill_action" in available and action_cols:
                    sa_cols = {
                        col["name"] for col in catalog._columns("skill_action", available)
                    }
                    if "action_id" in sa_cols:
                        action_ids: list[int] = []
                        action_to_skills: dict[int, list[int]] = {}
                        select_act = ", ".join(
                            _quote_ident(col) for col in ("skill_id", *action_cols)
                        )
                        unique_sids = sorted(set(all_skill_ids))
                        for offset in range(0, len(unique_sids), _UNIT_IN_CHUNK_SIZE):
                            _check_unit_cancel(cancel_event)
                            chunk = unique_sids[offset : offset + _UNIT_IN_CHUNK_SIZE]
                            placeholders = ", ".join("?" for _ in chunk)
                            for row in catalog.database.fetchall(
                                f'SELECT {select_act} FROM "skill_data" '
                                f'WHERE "skill_id" IN ({placeholders}) ORDER BY "skill_id"',
                                tuple(chunk),
                            ):
                                sid = _positive_id(row[0])
                                for raw_aid in row[1:]:
                                    aid = _positive_id(raw_aid)
                                    if aid is None:
                                        continue
                                    if aid not in action_ids:
                                        action_ids.append(aid)
                                    if sid is not None:
                                        s_list = action_to_skills.setdefault(aid, [])
                                        if sid not in s_list:
                                            s_list.append(sid)

                        if action_ids:
                            yield from _emit_chunked_id_rows(
                                table_name="skill_action",
                                id_column="action_id",
                                ids=action_ids,
                                extra_context_fn=lambda r: (
                                    {
                                        "linked_skill_ids": action_to_skills.get(
                                            _positive_id(r.get("action_id")), []
                                        )
                                    }
                                    if _positive_id(r.get("action_id")) in action_to_skills
                                    else None
                                ),
                                **common_kwargs,
                            )

    # 6. Character stories: story_detail and chara_story_status.
    _check_unit_cancel(cancel_event)
    if "story_detail" in available:
        st_cols = {col["name"] for col in catalog._columns("story_detail", available)}
        if "requirement_id" in st_cols:
            yield from _emit_table_rows(
                table_name="story_detail",
                where_sql='"requirement_id" = ?',
                params=(uid,),
                **common_kwargs,
            )

    if "chara_story_status" in available:
        css_col_infos = catalog._columns("chara_story_status", available)
        css_names = {col["name"] for col in css_col_infos}
        has_text = any(_is_text_like_col(col) for col in css_col_infos)
        if "unit_id" in css_names:
            columns, ids = ["unit_id"], [uid]
        else:
            columns = sorted(
                (name for name in css_names if re.fullmatch(r"chara_id_(\d+)", name)),
                key=lambda name: int(name.rsplit("_", 1)[1]),
            )
            ids = [uid, uid // 100] if uid >= 100_000 else [uid]
        if columns and has_text:
            yield from _emit_table_rows(
                table_name="chara_story_status",
                where_sql=" OR ".join(f"{_quote_ident(col)} = ?" for col in columns for _ in ids),
                params=ids * len(columns),
                **common_kwargs,
            )

    # 7. Unique equipment: unit_unique_equip(ment) -> unique_equipment_data (+ enhance_rate)
    _check_unit_cancel(cancel_event)
    equip_link_table = (
        "unit_unique_equip"
        if "unit_unique_equip" in available
        else ("unit_unique_equipment" if "unit_unique_equipment" in available else None)
    )
    if equip_link_table is not None:
        el_cols = {col["name"] for col in catalog._columns(equip_link_table, available)}
        link_equip_col = (
            "equip_id"
            if "equip_id" in el_cols
            else ("equipment_id" if "equipment_id" in el_cols else None)
        )
        if "unit_id" in el_cols and link_equip_col is not None:
            equip_rows = catalog.database.fetchall(
                f"SELECT {_quote_ident(link_equip_col)} FROM {_quote_ident(equip_link_table)} "
                'WHERE "unit_id" = ?',
                (uid,),
            )
            equip_ids = list(
                dict.fromkeys(
                    eid for row in equip_rows if (eid := _positive_id(row[0])) is not None
                )
            )
            if equip_ids:
                for target_table in (
                    "unique_equipment_data",
                    "unique_equipment_enhance_rate",
                ):
                    if target_table not in available:
                        continue
                    t_cols = {col["name"] for col in catalog._columns(target_table, available)}
                    t_id_col = (
                        "equipment_id"
                        if "equipment_id" in t_cols
                        else ("equip_id" if "equip_id" in t_cols else None)
                    )
                    if t_id_col is not None:
                        yield from _emit_chunked_id_rows(
                            table_name=target_table,
                            id_column=t_id_col,
                            ids=equip_ids,
                            **common_kwargs,
                        )


def export_unit_translation_jsonl(
    db_path: Path | str,
    unit_id: int,
    destination: Path | str,
    *,
    overwrite: bool = False,
    db_truth_version: str = "",
    db_source: str = "",
    cancel_event: Event | None = None,
) -> UnitJsonlExportReport:
    """Export all Japanese-bearing Master DB rows linked to ``unit_id`` as atomic JSONL."""
    uid = _validate_unit_id(unit_id)
    _check_unit_cancel(cancel_event)
    validated_db = _validate_readonly_db_path(db_path)
    out_path = validate_export_destination(destination, overwrite=overwrite, label="JSONL output")

    db = MDB(validated_db)
    try:
        catalog = MetadataCatalog(db)
        available = catalog._table_names()
        exists_in_unit_data, unit_name = _lookup_unit_name(catalog, available, uid)

        tables_matched: list[str] = []
        seen_tables: set[str] = set()

        def _tracked_stream() -> Iterator[dict[str, Any]]:
            for entry in iter_unit_translation_entries(
                catalog,
                uid,
                db_truth_version=db_truth_version,
                db_source=db_source,
                cancel_event=cancel_event,
            ):
                src_table = str(entry.get("source_table") or "")
                if src_table and src_table not in seen_tables:
                    seen_tables.add(src_table)
                    tables_matched.append(src_table)
                yield entry

        warnings: list[str] = []
        if exists_in_unit_data:
            entry_count = write_translation_entries_jsonl(
                _tracked_stream(),
                out_path,
                overwrite=overwrite,
            )
            if entry_count == 0:
                warnings.append(
                    "Unit found in unit_data, but no Japanese text entries were present."
                )
        else:
            stream = _tracked_stream()
            first = next(stream, None)
            if first is None:
                raise ValueError(
                    f"Unit ID {uid} was not found in {validated_db.name}."
                )
            entry_count = write_translation_entries_jsonl(
                itertools.chain((first,), stream),
                out_path,
                overwrite=overwrite,
            )

        return UnitJsonlExportReport(
            unit_id=uid,
            unit_name=unit_name,
            db_path=validated_db,
            output_path=out_path,
            entry_count=entry_count,
            tables_matched=tuple(tables_matched),
            db_truth_version=db_truth_version,
            db_source=db_source,
            warnings=tuple(warnings),
        )
    finally:
        db.close()
