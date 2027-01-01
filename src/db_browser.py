"""Read-only Master DB browser, safe SQL console, Character Map, and CSV export.

Uses Python stdlib + ``sqlite3`` only (zero GUI, Pillow, UnityPy, or network
dependencies). Every database connection enforces triple read-only isolation:
``build_sqlite_file_uri(..., mode="ro")``, ``PRAGMA query_only = ON``,
``set_progress_handler`` (cancellation + execution budget), and on the SQL
Console an explicit ``set_authorizer`` read-only allowlist.
"""
from __future__ import annotations

import csv
import math
import os
import re
import sqlite3
import stat
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import Any

from .config import staged_path
from .path_safety import build_sqlite_file_uri
from .translation_export import (
    _is_redirect,
    commit_staged_export_file,
    spreadsheet_safe_cell,
    validate_export_destination,
)

PAGE_SIZE_CHOICES: tuple[int, ...] = (50, 100, 250, 500, 1000)
DEFAULT_PAGE_SIZE = 100
MAX_SQL_CONSOLE_ROWS = 5_000
MAX_SQL_HISTORY = 20
MAX_CSV_EXPORT_ROWS = 100_000
DEFAULT_PROGRESS_TICK_LIMIT = 5_000_000
MAX_CELL_PREVIEW_CHARS = 500

_SQLITE_RECURSIVE = getattr(sqlite3, "SQLITE_RECURSIVE", 33)
_ALLOWED_READONLY_PRAGMAS = frozenset(
    {
        "table_info",
        "table_xinfo",
        "table_list",
        "index_list",
        "index_info",
        "foreign_key_list",
    }
)
_BLOCKED_SQL_FUNCTIONS = frozenset({"load_extension", "fts3_tokenizer"})
_IN_CHUNK_SIZE = 400

# Matches playable unit skill slot columns in unit_skill_data.
_SKILL_SLOT_RE = re.compile(
    r"(?:union_burst|sp_union_burst|main_skill_\d+|ex_skill_\d+|sp_skill_\d+|"
    r"main_skill_evolution_\d+|ex_skill_evolution_\d+|union_burst_evolution|"
    r"main_skill_revolution_\d+|sp_skill_evolution_\d+|sp_skill_revolution_\d+)$"
)
_ACTION_COL_RE = re.compile(r"^action_(\d+)$")
_CHARA_ID_COL_RE = re.compile(r"^chara_id_(\d+)$")
_FILTER_OP_RE = re.compile(r"^\s*([^=<>!:\s;]+)\s*(!=|>=|<=|=|>|<)(.*)$")
_FILTER_COLON_RE = re.compile(r"^\s*([^=<>!:\s;]+)\s*:\s*(.*)$")
_FILTER_SPACE_RE = re.compile(r"^\s*([^=<>!:\s;]+)\s+(.+)$")
_WHITESPACE_COLLAPSE_RE = re.compile(r"[\r\n\t]+")


class DbBrowserCancelled(RuntimeError):
    """Raised when a read-only DB browser operation is cancelled."""


class DbBrowserQueryError(ValueError):
    """Raised when a table, column, filter, character lookup, or SQL query is invalid."""


@dataclass(frozen=True)
class TableSummary:
    name: str
    row_count: int
    column_count: int


@dataclass(frozen=True)
class DbOverview:
    db_path: Path
    size_bytes: int
    table_count: int
    total_rows: int
    empty_tables: int
    tables: tuple[TableSummary, ...]


@dataclass(frozen=True)
class TableColumnSchema:
    cid: int
    name: str
    col_type: str
    notnull: bool
    default_value: str | None
    pk: int


@dataclass(frozen=True)
class TableSchemaInfo:
    table_name: str
    columns: tuple[TableColumnSchema, ...]
    indexes: tuple[str, ...]
    create_sql: str


@dataclass(frozen=True)
class TablePageResult:
    table_name: str
    columns: tuple[str, ...]
    visible_columns: tuple[str, ...]
    visible_indices: tuple[int, ...]
    rows: tuple[tuple[str, ...], ...]
    full_rows: tuple[tuple[str, ...], ...]
    page: int
    page_size: int
    total_rows: int
    page_count: int
    hidden_empty_columns: int


@dataclass(frozen=True)
class ValueReferenceHit:
    table_name: str
    column_name: str
    match_count: int


@dataclass(frozen=True)
class GlobalSearchHit:
    table_name: str
    match_count: int


@dataclass(frozen=True)
class SqlQueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    row_count: int
    truncated: bool
    elapsed_ms: float


@dataclass(frozen=True)
class CharacterMapSection:
    title: str
    source_table: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class CharacterMapResult:
    unit_id: int
    unit_name: str
    unit_name_jp: str
    sections: tuple[CharacterMapSection, ...]
    related_tables: tuple[ValueReferenceHit, ...]
    warnings: tuple[str, ...]
    prev_unit_id: int | None = None
    next_unit_id: int | None = None


def _check_cancel(cancel_event: Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise DbBrowserCancelled("Database query cancelled.")


def _validate_db_path(db_path: Path | str) -> Path:
    raw = os.fspath(db_path) if isinstance(db_path, Path) else str(db_path or "")
    if not raw or not raw.strip() or "\x00" in raw:
        raise ValueError("Database path is empty or contains a NUL byte.")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    for ancestor in (*reversed(path.parents), path):
        if _is_redirect(ancestor):
            raise ValueError(f"Refusing symlink or reparse point path: {ancestor}")
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Database file not found: {path}") from exc
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Database path is not a regular file: {path}")
    return path


def _readonly_authorizer(
    action: int,
    arg1: str | None,
    arg2: str | None,
    dbname: str | None,
    source: str | None,
) -> int:
    del dbname, source
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, _SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        func_name = (arg2 or "").strip().casefold()
        if func_name in _BLOCKED_SQL_FUNCTIONS:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA:
        pragma_name = (arg1 or "").strip().casefold()
        if pragma_name in _ALLOWED_READONLY_PRAGMAS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


@contextmanager
def _open_readonly_db(
    db_path: Path | str,
    *,
    cancel_event: Event | None = None,
    max_ticks: int = DEFAULT_PROGRESS_TICK_LIMIT,
    timeout_seconds: float | None = 30.0,
    strict_authorizer: bool = False,
) -> Iterator[tuple[sqlite3.Connection, Path]]:
    """Open a validated SQLite file with triple read-only isolation."""
    _check_cancel(cancel_event)
    validated = _validate_db_path(db_path)
    tick_limit = max(1, int(max_ticks))
    uri = build_sqlite_file_uri(validated, mode="ro")
    deadline = None if timeout_seconds is None else time.monotonic() + timeout_seconds
    conn = sqlite3.connect(uri, uri=True, timeout=2.0)
    state = {"ticks": 0, "cancelled": False, "timed_out": False}

    def _progress() -> int:
        if cancel_event is not None and cancel_event.is_set():
            state["cancelled"] = True
            return 1
        state["ticks"] += 1
        if state["ticks"] > tick_limit or (
            deadline is not None and (state["ticks"] & 63) == 0 and time.monotonic() >= deadline
        ):
            state["timed_out"] = True
            return 1
        return 0

    try:
        conn.text_factory = lambda b: b.decode("utf-8", errors="replace")
        conn.execute("PRAGMA query_only = ON")
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.set_progress_handler(_progress, 1_000)
        if strict_authorizer:
            conn.set_authorizer(_readonly_authorizer)
        try:
            yield conn, validated
        except sqlite3.OperationalError as exc:
            if state["cancelled"] or (cancel_event is not None and cancel_event.is_set()):
                raise DbBrowserCancelled("Database query cancelled.") from exc
            if state["timed_out"]:
                raise TimeoutError("Query exceeded read-only execution budget.") from exc
            raise
    finally:
        try:
            conn.set_authorizer(None)
        except sqlite3.Error:
            pass
        try:
            conn.set_progress_handler(None, 0)
        except sqlite3.Error:
            pass
        conn.close()


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _escape_like(value: str) -> str:
    return value.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def _is_blob_type(col_type: str) -> bool:
    return "BLOB" in (col_type or "").upper()


def _is_int_affinity(col_type: str) -> bool:
    return "INT" in (col_type or "").upper()


def _is_real_affinity(col_type: str) -> bool:
    upper = (col_type or "").upper()
    return any(tok in upper for tok in ("REAL", "FLOA", "DOUB"))


def _parse_int_strict(text: str) -> int | None:
    stripped = text.strip()
    if not stripped:
        return None
    if stripped[0] in "+-":
        digits = stripped[1:]
    else:
        digits = stripped
    if not digits or not digits.isascii() or not digits.isdigit():
        return None
    try:
        return int(stripped)
    except ValueError:
        return None


def _parse_number(text: str) -> int | float | None:
    as_int = _parse_int_strict(text)
    if as_int is not None:
        return as_int
    stripped = text.strip()
    if not stripped:
        return None
    try:
        value = float(stripped)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def _positive_int(value: Any) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if parsed > 0 else None


def _format_cell_full(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<BLOB {len(value)} bytes>"
    return str(value)


def _csv_safe_cell(value: Any, *, numeric_text: bool = False) -> str:
    if type(value) is int or (isinstance(value, float) and math.isfinite(value)):
        return str(value)
    # SQL console cells have already been formatted.
    if numeric_text and isinstance(value, str) and re.fullmatch(
        r"-(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value
    ) and math.isfinite(float(value)):
        return value
    return spreadsheet_safe_cell(_format_cell_full(value))


def _format_cell_preview(full_text: str) -> str:
    flat = _WHITESPACE_COLLAPSE_RE.sub(" ", full_text)
    if len(flat) > MAX_CELL_PREVIEW_CHARS:
        return flat[: MAX_CELL_PREVIEW_CHARS - 1] + "\u2026"
    return flat


def _list_ordinary_tables(conn: sqlite3.Connection) -> tuple[str, ...]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name"
    ).fetchall()
    return tuple(str(row[0]) for row in rows if row and row[0])


def _resolve_table_name(conn: sqlite3.Connection, table_name: str) -> str:
    clean = str(table_name or "").strip()
    if not clean:
        raise DbBrowserQueryError("Table name is empty.")
    tables = _list_ordinary_tables(conn)
    if clean in tables:
        return clean
    folded = clean.casefold()
    for name in tables:
        if name.casefold() == folded:
            return name
    raise DbBrowserQueryError(f"Table does not exist in active database: {clean!r}")


def _table_columns_info(conn: sqlite3.Connection, table_name: str) -> tuple[TableColumnSchema, ...]:
    rows = conn.execute(f"PRAGMA table_info({_quote_ident(table_name)})").fetchall()
    result: list[TableColumnSchema] = []
    for row in rows:
        default_val = None if row[4] is None else str(row[4])
        result.append(
            TableColumnSchema(
                cid=int(row[0]),
                name=str(row[1]),
                col_type=str(row[2] or ""),
                notnull=bool(row[3]),
                default_value=default_val,
                pk=int(row[5]),
            )
        )
    return tuple(result)


def parse_column_filter_text(
    text: str,
    valid_columns: Sequence[str] | None = None,
) -> tuple[tuple[str, str], ...]:
    """Parse ``col=val; col2>=3; col3!=null`` filter text into ``(column, expr)`` pairs."""
    raw = str(text or "").strip()
    if not raw:
        return ()

    col_lookup: dict[str, str] | None = None
    if valid_columns is not None:
        col_lookup = {str(col).casefold(): str(col) for col in valid_columns}

    parsed: list[tuple[str, str]] = []
    for segment in raw.split(";"):
        token = segment.strip()
        if not token:
            continue
        match = _FILTER_OP_RE.match(token)
        if match is not None:
            col_raw, op, rhs = match.group(1), match.group(2), match.group(3).strip()
            if op in {"!=", ">=", "<=", ">", "<"} and not rhs:
                raise DbBrowserQueryError(f"Missing filter value after '{op}' in {token!r}.")
            expr = f"{op}{rhs}"
        else:
            match = _FILTER_COLON_RE.match(token)
            if match is not None:
                col_raw, rhs = match.group(1), match.group(2).strip()
                if not rhs:
                    raise DbBrowserQueryError(f"Missing filter value after ':' in {token!r}.")
                expr = rhs
            else:
                match = _FILTER_SPACE_RE.match(token)
                if match is None:
                    raise DbBrowserQueryError(
                        f"Invalid column filter segment {token!r}. "
                        "Use forms like col=val, col>=3, col!=null, or col:text."
                    )
                col_raw, expr = match.group(1), match.group(2).strip()

        col_name = col_raw
        if col_lookup is not None:
            canonical = col_lookup.get(col_raw.casefold())
            if canonical is None:
                raise DbBrowserQueryError(f"Unknown column in filter: {col_raw!r}")
            col_name = canonical
        parsed.append((col_name, expr))

    return tuple(parsed)


def parse_column_filter_clause(
    column: str,
    expr: str,
    *,
    col_type: str = "",
) -> tuple[str, tuple[Any, ...]]:
    """Convert one validated ``(column, expr)`` pair into a parameterized SQL predicate."""
    quoted = _quote_ident(column)
    clean = str(expr or "").strip()
    lowered = clean.casefold()

    if lowered in {"null", "=null"}:
        return f"{quoted} IS NULL", ()
    if lowered in {"!null", "!=null"}:
        return f"{quoted} IS NOT NULL", ()

    for op in (">=", "<=", ">", "<"):
        if clean.startswith(op):
            rhs = clean[len(op) :].strip()
            number = _parse_number(rhs)
            if number is None:
                raise DbBrowserQueryError(
                    f"Operator '{op}' on column {column!r} requires a numeric value, got {rhs!r}."
                )
            return f"{quoted} {op} ?", (number,)

    if clean.startswith("!="):
        rhs = clean[2:].strip()
        if rhs.casefold() == "null":
            return f"{quoted} IS NOT NULL", ()
        if _is_int_affinity(col_type):
            as_int = _parse_int_strict(rhs)
            if as_int is not None:
                return f"{quoted} != ?", (as_int,)
        return f"CAST({quoted} AS TEXT) != ?", (rhs,)

    if clean.startswith("="):
        rhs = clean[1:].strip()
        if rhs.casefold() == "null":
            return f"{quoted} IS NULL", ()
        if _is_int_affinity(col_type):
            as_int = _parse_int_strict(rhs)
            if as_int is not None:
                return f"{quoted} = ?", (as_int,)
        if _is_real_affinity(col_type):
            as_num = _parse_number(rhs)
            if as_num is not None:
                return f"{quoted} = ?", (float(as_num),)
        return f"CAST({quoted} AS TEXT) = ?", (rhs,)

    pattern = f"%{_escape_like(clean)}%"
    return f"CAST({quoted} AS TEXT) LIKE ? ESCAPE '!'", (pattern,)


def _normalize_column_filters(
    column_filters: Mapping[str, str] | Sequence[tuple[str, str]] | str | None,
    col_schemas: tuple[TableColumnSchema, ...],
) -> tuple[tuple[str, str, str], ...]:
    if not column_filters:
        return ()
    col_map = {col.name.casefold(): col for col in col_schemas}
    if isinstance(column_filters, str):
        pairs = parse_column_filter_text(column_filters, [c.name for c in col_schemas])
    elif isinstance(column_filters, Mapping):
        pairs = tuple((str(k), str(v)) for k, v in column_filters.items() if str(v).strip() != "")
    else:
        pairs = tuple((str(k), str(v)) for k, v in column_filters)

    resolved: list[tuple[str, str, str]] = []
    for raw_col, raw_expr in pairs:
        schema = col_map.get(str(raw_col).strip().casefold())
        if schema is None:
            raise DbBrowserQueryError(f"Unknown column in filter: {raw_col!r}")
        if _is_blob_type(schema.col_type):
            raise DbBrowserQueryError(f"Cannot filter on BLOB column: {schema.name!r}")
        resolved.append((schema.name, str(raw_expr), schema.col_type))
    return tuple(resolved)


def _exact_value_predicate(
    column: TableColumnSchema, value: str | None
) -> tuple[str, tuple[Any, ...]]:
    quoted = _quote_ident(column.name)
    if value is None:
        return f"{quoted} IS NULL", ()
    number = _parse_int_strict(value) if value == value.strip() else None
    if number is not None and -(1 << 63) <= number < (1 << 63):
        if not column.col_type.strip():
            return f"{quoted} = ? OR {quoted} = ?", (number, value)
        if _is_int_affinity(column.col_type):
            return f"{quoted} = ?", (number,)
    return f"CAST({quoted} AS TEXT) = ? COLLATE BINARY", (value,)


def _build_table_where(
    col_schemas: tuple[TableColumnSchema, ...],
    *,
    search: str = "",
    column_filters: Mapping[str, str] | Sequence[tuple[str, str]] | str | None = None,
    exact_column_filter: tuple[str, str] | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    clean_search = str(search or "").strip()
    if clean_search:
        searchable = [col for col in col_schemas if not _is_blob_type(col.col_type)]
        if searchable:
            pattern = f"%{_escape_like(clean_search)}%"
            or_parts: list[str] = []
            for col in searchable:
                or_parts.append(f"CAST({_quote_ident(col.name)} AS TEXT) LIKE ? ESCAPE '!'")
                params.append(pattern)
            clauses.append("(" + " OR ".join(or_parts) + ")")

    if exact_column_filter is not None:
        name, value = exact_column_filter
        column = next((col for col in col_schemas if col.name == name), None)
        if column is None or _is_blob_type(column.col_type):
            raise DbBrowserQueryError(f"Invalid exact filter column: {name!r}")
        predicate, bindings = _exact_value_predicate(column, value)
        clauses.append(f"({predicate})")
        params.extend(bindings)
    else:
        for name, expr, kind in _normalize_column_filters(column_filters, col_schemas):
            sql_part, part_params = parse_column_filter_clause(name, expr, col_type=kind)
            clauses.append(f"({sql_part})")
            params.extend(part_params)

    if not clauses:
        return "", params
    return " WHERE " + " AND ".join(clauses), params


def _build_order_by(
    conn: sqlite3.Connection,
    table_name: str,
    col_schemas: tuple[TableColumnSchema, ...],
    sort_column: str | None,
    sort_desc: bool,
) -> str:
    if not sort_column:
        keys = sorted((col for col in col_schemas if col.pk > 0), key=lambda col: col.pk)
        if keys:
            return " ORDER BY " + ", ".join(f"{_quote_ident(col.name)} ASC" for col in keys)
        schema = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table_name,)
        ).fetchone()
        if schema and not re.search(r"\bWITHOUT\s+ROWID\b", schema[0] or "", re.IGNORECASE):
            names = {col.name.casefold() for col in col_schemas}
            for alias in ("_rowid_", "rowid", "oid"):
                if alias not in names:
                    return f" ORDER BY {_quote_ident(alias)} ASC"
        return ""
    col_map = {col.name.casefold(): col for col in col_schemas}
    schema = col_map.get(str(sort_column).strip().casefold())
    if schema is None:
        raise DbBrowserQueryError(f"Unknown sort column: {sort_column!r}")
    if _is_blob_type(schema.col_type):
        raise DbBrowserQueryError(f"Cannot sort by BLOB column: {schema.name!r}")
    direction = "DESC" if sort_desc else "ASC"
    return f" ORDER BY {_quote_ident(schema.name)} {direction}"


def inspect_database_overview(
    db_path: Path | str,
    *,
    cancel_event: Event | None = None,
) -> DbOverview:
    """List ordinary user tables with exact row and column counts."""
    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, validated):
        size_bytes = validated.stat().st_size
        table_names = _list_ordinary_tables(conn)
        summaries: list[TableSummary] = []
        total_rows = 0
        empty_tables = 0
        for name in table_names:
            _check_cancel(cancel_event)
            cols = _table_columns_info(conn, name)
            row = conn.execute(f"SELECT COUNT(*) FROM {_quote_ident(name)}").fetchone()
            row_count = int(row[0]) if row else 0
            total_rows += row_count
            if row_count == 0:
                empty_tables += 1
            summaries.append(
                TableSummary(name=name, row_count=row_count, column_count=len(cols))
            )
        return DbOverview(
            db_path=validated,
            size_bytes=size_bytes,
            table_count=len(summaries),
            total_rows=total_rows,
            empty_tables=empty_tables,
            tables=tuple(summaries),
        )


def get_table_schema(
    db_path: Path | str,
    table_name: str,
    *,
    cancel_event: Event | None = None,
) -> TableSchemaInfo:
    """Inspect columns, indexes, and ``CREATE TABLE`` SQL for one validated table."""
    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, _validated):
        resolved = _resolve_table_name(conn, table_name)
        columns = _table_columns_info(conn, resolved)
        idx_rows = conn.execute(f"PRAGMA index_list({_quote_ident(resolved)})").fetchall()
        indexes = tuple(str(row[1]) for row in idx_rows if len(row) > 1 and row[1])
        sql_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
            (resolved,),
        ).fetchone()
        create_sql = str(sql_row[0] or "") if sql_row else ""
        return TableSchemaInfo(
            table_name=resolved,
            columns=columns,
            indexes=indexes,
            create_sql=create_sql,
        )


def query_table_page(
    db_path: Path | str,
    table_name: str,
    *,
    page: int = 0,
    page_size: int = DEFAULT_PAGE_SIZE,
    search: str = "",
    column_filters: Mapping[str, str] | Sequence[tuple[str, str]] | str | None = None,
    exact_column_filter: tuple[str, str] | None = None,
    sort_column: str | None = None,
    sort_desc: bool = False,
    hide_empty_cols: bool = False,
    cancel_event: Event | None = None,
) -> TablePageResult:
    """Query one bounded, filtered, sorted page from a validated SQLite table."""
    clamped_size = max(1, min(1000, int(page_size)))
    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, _validated):
        resolved = _resolve_table_name(conn, table_name)
        col_schemas = _table_columns_info(conn, resolved)
        columns = tuple(col.name for col in col_schemas)
        where_sql, params = _build_table_where(
            col_schemas, search=search, column_filters=column_filters,
            exact_column_filter=exact_column_filter,
        )
        order_sql = _build_order_by(conn, resolved, col_schemas, sort_column, sort_desc)

        count_row = conn.execute(
            f"SELECT COUNT(*) FROM {_quote_ident(resolved)}{where_sql}",
            tuple(params),
        ).fetchone()
        total_rows = int(count_row[0]) if count_row else 0

        if total_rows == 0:
            return TablePageResult(
                table_name=resolved,
                columns=columns,
                visible_columns=columns,
                visible_indices=tuple(range(len(columns))),
                rows=(),
                full_rows=(),
                page=0,
                page_size=clamped_size,
                total_rows=0,
                page_count=0,
                hidden_empty_columns=0,
            )

        page_count = (total_rows + clamped_size - 1) // clamped_size
        clamped_page = max(0, min(int(page), page_count - 1))
        offset = clamped_page * clamped_size

        select_cols = ", ".join(_quote_ident(col) for col in columns)
        raw_rows = conn.execute(
            f"SELECT {select_cols} FROM {_quote_ident(resolved)}"
            f"{where_sql}{order_sql} LIMIT ? OFFSET ?",
            (*params, clamped_size, offset),
        ).fetchall()

        full_rows = tuple(
            tuple(_format_cell_full(cell) for cell in row) for row in raw_rows
        )
        preview_full = tuple(
            tuple(_format_cell_preview(cell) for cell in row) for row in full_rows
        )

        if hide_empty_cols and columns and full_rows:
            kept = [
                idx
                for idx in range(len(columns))
                if any(row[idx] not in ("", "0") for row in full_rows)
            ]
            if not kept:
                kept = [0]
            visible_indices = tuple(kept)
            visible_columns = tuple(columns[idx] for idx in visible_indices)
            hidden_empty = len(columns) - len(visible_indices)
            visible_rows = tuple(
                tuple(row[idx] for idx in visible_indices) for row in preview_full
            )
        else:
            visible_indices = tuple(range(len(columns)))
            visible_columns = columns
            hidden_empty = 0
            visible_rows = preview_full

        return TablePageResult(
            table_name=resolved,
            columns=columns,
            visible_columns=visible_columns,
            visible_indices=visible_indices,
            rows=visible_rows,
            full_rows=full_rows,
            page=clamped_page,
            page_size=clamped_size,
            total_rows=total_rows,
            page_count=page_count,
            hidden_empty_columns=hidden_empty,
        )


def export_table_query_to_csv(
    db_path: Path | str,
    table_name: str,
    destination: Path | str,
    *,
    search: str = "",
    column_filters: Mapping[str, str] | Sequence[tuple[str, str]] | str | None = None,
    exact_column_filter: tuple[str, str] | None = None,
    sort_column: str | None = None,
    sort_desc: bool = False,
    columns: Sequence[str] | None = None,
    overwrite: bool = False,
    max_rows: int = MAX_CSV_EXPORT_ROWS,
    cancel_event: Event | None = None,
) -> int:
    """Stream all matching rows across pages into an atomic, formula-hardened UTF-8 BOM CSV."""
    dest = validate_export_destination(destination, overwrite=overwrite, label="Export destination")
    row_limit = max(1, min(MAX_CSV_EXPORT_ROWS, int(max_rows)))

    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, _validated):
        resolved = _resolve_table_name(conn, table_name)
        col_schemas = _table_columns_info(conn, resolved)
        col_lookup = {col.name.casefold(): col.name for col in col_schemas}

        if columns is not None:
            selected_cols: list[str] = []
            for requested in columns:
                canonical = col_lookup.get(str(requested).strip().casefold())
                if canonical is None:
                    raise DbBrowserQueryError(f"Unknown export column: {requested!r}")
                selected_cols.append(canonical)
            if not selected_cols:
                raise DbBrowserQueryError("At least one column is required for CSV export.")
            export_cols = tuple(selected_cols)
        else:
            export_cols = tuple(col.name for col in col_schemas)

        where_sql, params = _build_table_where(
            col_schemas, search=search, column_filters=column_filters,
            exact_column_filter=exact_column_filter,
        )
        order_sql = _build_order_by(conn, resolved, col_schemas, sort_column, sort_desc)
        select_sql = ", ".join(_quote_ident(col) for col in export_cols)

        dest.parent.mkdir(parents=True, exist_ok=True)
        if _is_redirect(dest.parent):
            raise ValueError(f"Refusing symlink or reparse point directory: {dest.parent}")

        cursor = conn.execute(
            f"SELECT {select_sql} FROM {_quote_ident(resolved)}"
            f"{where_sql}{order_sql} LIMIT ?",
            (*params, row_limit),
        )
        written = 0
        with staged_path(dest) as tmp:
            with tmp.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                writer.writerow([spreadsheet_safe_cell(col) for col in export_cols])
                while True:
                    _check_cancel(cancel_event)
                    batch = cursor.fetchmany(1_000)
                    if not batch:
                        break
                    for row in batch:
                        writer.writerow([_csv_safe_cell(cell) for cell in row])
                        written += 1
                handle.flush()
                os.fsync(handle.fileno())
            commit_staged_export_file(tmp, dest, overwrite=overwrite)
        return written


def export_rows_to_csv(
    destination: Path | str,
    columns: Sequence[str],
    rows: Sequence[Sequence[Any]],
    *,
    overwrite: bool = False,
) -> int:
    """Write bounded tabular rows (such as SQL Console output) atomically with CSV formula safety."""
    dest = validate_export_destination(destination, overwrite=overwrite, label="Export destination")
    export_cols = tuple(str(col) for col in columns)
    if not export_cols:
        raise DbBrowserQueryError("No columns to export.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if _is_redirect(dest.parent):
        raise ValueError(f"Refusing symlink or reparse point directory: {dest.parent}")

    written = 0
    with staged_path(dest) as tmp:
        with tmp.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow([spreadsheet_safe_cell(col) for col in export_cols])
            for row in rows:
                writer.writerow([_csv_safe_cell(cell, numeric_text=True) for cell in row])
                written += 1
            handle.flush()
            os.fsync(handle.fileno())
        commit_staged_export_file(tmp, dest, overwrite=overwrite)
    return written


def _find_value_references_conn(
    conn: sqlite3.Connection,
    column_name: str,
    value: Any,
    *,
    exclude_table: str | None = None,
    max_tables: int = 64,
    cancel_event: Event | None = None,
) -> tuple[ValueReferenceHit, ...]:
    target_col_fold = str(column_name or "").strip().casefold()
    if not target_col_fold:
        raise DbBrowserQueryError("Column name for reference search is empty.")
    value_text = str("" if value is None else value)
    if not value_text.strip():
        raise DbBrowserQueryError("Value for reference search is empty.")

    exclude_fold = str(exclude_table or "").strip().casefold()
    limit = max(1, int(max_tables))

    hits: list[ValueReferenceHit] = []
    for table in _list_ordinary_tables(conn):
        _check_cancel(cancel_event)
        if exclude_fold and table.casefold() == exclude_fold:
            continue
        col_schemas = _table_columns_info(conn, table)
        matched_col: TableColumnSchema | None = None
        for col in col_schemas:
            if col.name.casefold() == target_col_fold:
                matched_col = col
                break
        if matched_col is None or _is_blob_type(matched_col.col_type):
            continue

        quoted_table = _quote_ident(table)
        predicate, bindings = _exact_value_predicate(matched_col, value_text)
        row = conn.execute(
            f"SELECT COUNT(*) FROM {quoted_table} WHERE {predicate}", bindings
        ).fetchone()
        count = int(row[0]) if row else 0
        if count > 0:
            hits.append(
                ValueReferenceHit(
                    table_name=table,
                    column_name=matched_col.name,
                    match_count=count,
                )
            )

    hits.sort(key=lambda item: (-item.match_count, item.table_name))
    return tuple(hits[:limit])


def find_value_references(
    db_path: Path | str,
    column_name: str,
    value: Any,
    *,
    exclude_table: str | None = None,
    max_tables: int = 64,
    cancel_event: Event | None = None,
) -> tuple[ValueReferenceHit, ...]:
    """Find other tables containing ``column_name = value`` while preserving SQLite index usage."""
    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, _validated):
        return _find_value_references_conn(
            conn,
            column_name,
            value,
            exclude_table=exclude_table,
            max_tables=max_tables,
            cancel_event=cancel_event,
        )


def global_search_tables(
    db_path: Path | str,
    query: str,
    *,
    max_tables: int = 64,
    cancel_event: Event | None = None,
) -> tuple[GlobalSearchHit, ...]:
    """Search non-empty ordinary tables for ``query`` across non-BLOB columns."""
    clean = str(query or "").strip()
    if not clean:
        raise DbBrowserQueryError("Global search query is empty.")
    limit = max(1, int(max_tables))
    pattern = f"%{_escape_like(clean)}%"
    parsed_int = _parse_int_strict(clean)

    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, _validated):
        hits: list[GlobalSearchHit] = []
        for table in _list_ordinary_tables(conn):
            _check_cancel(cancel_event)
            quoted_table = _quote_ident(table)
            has_row = conn.execute(f"SELECT 1 FROM {quoted_table} LIMIT 1").fetchone()
            if has_row is None:
                continue
            searchable = [
                col for col in _table_columns_info(conn, table) if not _is_blob_type(col.col_type)
            ]
            if not searchable:
                continue

            parts: list[str] = []
            params: list[Any] = []
            for col in searchable:
                quoted_col = _quote_ident(col.name)
                col_lower = col.name.casefold()
                if (
                    parsed_int is not None
                    and _is_int_affinity(col.col_type)
                    and (col_lower == "id" or col_lower.endswith("_id"))
                ):
                    parts.append(f"{quoted_col} = ?")
                    params.append(parsed_int)
                parts.append(f"CAST({quoted_col} AS TEXT) LIKE ? ESCAPE '!'")
                params.append(pattern)

            row = conn.execute(
                f"SELECT COUNT(*) FROM {quoted_table} WHERE " + " OR ".join(parts),
                tuple(params),
            ).fetchone()
            count = int(row[0]) if row else 0
            if count > 0:
                hits.append(GlobalSearchHit(table_name=table, match_count=count))

        hits.sort(key=lambda item: (-item.match_count, item.table_name))
        return tuple(hits[:limit])


def _validate_single_sql_statement(sql: str) -> str:
    """Reject empty or multi-statement SQL while respecting SQLite quotes and comments."""
    raw = str(sql or "").strip()
    if not raw:
        raise DbBrowserQueryError("SQL query is empty.")

    length = len(raw)
    idx = 0
    seen_semicolon_at: int | None = None
    has_code_before_semi = False

    while idx < length:
        ch = raw[idx]

        # Skip whitespace
        if ch.isspace():
            idx += 1
            continue

        # Line comment: -- ...\n
        if ch == "-" and idx + 1 < length and raw[idx + 1] == "-":
            idx += 2
            while idx < length and raw[idx] != "\n":
                idx += 1
            continue

        # Block comment: /* ... */
        if ch == "/" and idx + 1 < length and raw[idx + 1] == "*":
            idx += 2
            closed = False
            while idx + 1 < length:
                if raw[idx] == "*" and raw[idx + 1] == "/":
                    idx += 2
                    closed = True
                    break
                idx += 1
            if not closed:
                raise DbBrowserQueryError("Unterminated block comment in SQL query.")
            continue

        if seen_semicolon_at is not None:
            raise DbBrowserQueryError("Multiple SQL statements are not allowed.")

        if ch == ";":
            if not has_code_before_semi:
                raise DbBrowserQueryError("SQL query is empty.")
            seen_semicolon_at = idx
            idx += 1
            continue

        has_code_before_semi = True

        # Single-quoted string or double-quoted / backtick identifier
        if ch in ("'", '"', "`"):
            quote_char = ch
            idx += 1
            closed = False
            while idx < length:
                if raw[idx] == quote_char:
                    if idx + 1 < length and raw[idx + 1] == quote_char:
                        idx += 2
                        continue
                    idx += 1
                    closed = True
                    break
                idx += 1
            if not closed:
                raise DbBrowserQueryError(f"Unterminated {quote_char} literal in SQL query.")
            continue

        # Bracketed identifier: [col]
        if ch == "[":
            idx += 1
            closed = False
            while idx < length:
                if raw[idx] == "]":
                    idx += 1
                    closed = True
                    break
                idx += 1
            if not closed:
                raise DbBrowserQueryError("Unterminated bracket identifier in SQL query.")
            continue

        idx += 1

    if not has_code_before_semi:
        raise DbBrowserQueryError("SQL query is empty.")

    if seen_semicolon_at is not None:
        return raw[:seen_semicolon_at].strip()
    return raw


def execute_readonly_sql(
    db_path: Path | str,
    sql: str,
    *,
    max_rows: int = MAX_SQL_CONSOLE_ROWS,
    max_ticks: int = DEFAULT_PROGRESS_TICK_LIMIT,
    timeout_seconds: float | None = 30.0,
    cancel_event: Event | None = None,
) -> SqlQueryResult:
    """Execute one strictly read-only SQL statement under ``set_authorizer`` + tick budget."""
    statement = _validate_single_sql_statement(sql)
    row_limit = max(1, min(MAX_SQL_CONSOLE_ROWS, int(max_rows)))

    started = time.perf_counter()
    try:
        with _open_readonly_db(
            db_path,
            cancel_event=cancel_event,
            max_ticks=max_ticks,
            timeout_seconds=timeout_seconds,
            strict_authorizer=True,
        ) as (conn, _validated):
            cursor = conn.execute(statement)
            description = cursor.description
            if not description:
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                return SqlQueryResult(
                    columns=(),
                    rows=(),
                    row_count=0,
                    truncated=False,
                    elapsed_ms=elapsed_ms,
                )
            columns = tuple(str(col[0]) for col in description)
            fetched = cursor.fetchmany(row_limit + 1)
            truncated = len(fetched) > row_limit
            trimmed = fetched[:row_limit]
            formatted_rows = tuple(
                tuple(_format_cell_full(cell) for cell in row) for row in trimmed
            )
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            return SqlQueryResult(
                columns=columns,
                rows=formatted_rows,
                row_count=len(formatted_rows),
                truncated=truncated,
                elapsed_ms=elapsed_ms,
            )
    except (DbBrowserCancelled, DbBrowserQueryError, TimeoutError, FileNotFoundError, ValueError):
        raise
    except sqlite3.Error as exc:
        raise DbBrowserQueryError(f"Read-only SQL error: {exc}") from exc


def _fetch_in_chunks(
    conn: sqlite3.Connection,
    table_name: str,
    id_column: str,
    ids: Sequence[int],
    select_columns: Sequence[str],
    *,
    cancel_event: Event | None = None,
) -> list[tuple[Any, ...]]:
    unique_ids = list(dict.fromkeys(ids))
    if not unique_ids:
        return []
    quoted_table = _quote_ident(table_name)
    quoted_id = _quote_ident(id_column)
    select_sql = ", ".join(_quote_ident(col) for col in select_columns)
    rows: list[tuple[Any, ...]] = []
    for offset in range(0, len(unique_ids), _IN_CHUNK_SIZE):
        _check_cancel(cancel_event)
        chunk = unique_ids[offset : offset + _IN_CHUNK_SIZE]
        placeholders = ", ".join("?" for _ in chunk)
        rows.extend(
            conn.execute(
                f"SELECT {select_sql} FROM {quoted_table} "
                f"WHERE {quoted_id} IN ({placeholders})",
                tuple(chunk),
            ).fetchall()
        )
    return rows


def _resolve_unit_row(
    conn: sqlite3.Connection,
    unit_cols: tuple[str, ...],
    query: str,
    *,
    alias_catalog: Any | None = None,
) -> tuple[dict[str, Any], list[str]]:
    clean = str(query or "").strip()
    if not clean:
        raise DbBrowserQueryError("Enter a unit ID, name, or alias to load Character Map.")

    warnings: list[str] = []
    select_sql = ", ".join(_quote_ident(col) for col in unit_cols)
    name_cols = [col for col in ("unit_name", "unit_name_jp", "kana") if col in unit_cols]

    def _fetch_by_id(uid: int) -> dict[str, Any] | None:
        row = conn.execute(
            f'SELECT {select_sql} FROM "unit_data" WHERE "unit_id" = ? LIMIT 1',
            (uid,),
        ).fetchone()
        return dict(zip(unit_cols, row)) if row is not None else None

    # 1. Exact integer unit_id
    parsed_id = _parse_int_strict(clean)
    if parsed_id is not None:
        found = _fetch_by_id(parsed_id)
        if found is not None:
            return found, warnings
        raise DbBrowserQueryError(f"Unit ID {parsed_id} was not found in unit_data.")

    # 2. Direct case-insensitive exact then substring match on available name/kana columns
    if name_cols:
        exact_where = " OR ".join(
            f"LOWER(CAST({_quote_ident(col)} AS TEXT)) = LOWER(?)" for col in name_cols
        )
        exact_rows = conn.execute(
            f'SELECT {select_sql} FROM "unit_data" WHERE {exact_where} ORDER BY "unit_id" LIMIT 10',
            tuple(clean for _ in name_cols),
        ).fetchall()
        if exact_rows:
            if len(exact_rows) > 1:
                other_ids = [str(r[unit_cols.index("unit_id")]) for r in exact_rows[1:5]]
                warnings.append(
                    f"Multiple exact matches for {clean!r}; showing first (other IDs: {', '.join(other_ids)})."
                )
            return dict(zip(unit_cols, exact_rows[0])), warnings

        pattern = f"%{_escape_like(clean)}%"
        like_where = " OR ".join(
            f"CAST({_quote_ident(col)} AS TEXT) LIKE ? ESCAPE '!'" for col in name_cols
        )
        like_rows = conn.execute(
            f'SELECT {select_sql} FROM "unit_data" WHERE {like_where} ORDER BY "unit_id" LIMIT 10',
            tuple(pattern for _ in name_cols),
        ).fetchall()
        if like_rows:
            if len(like_rows) > 1:
                other_ids = [str(r[unit_cols.index("unit_id")]) for r in like_rows[1:5]]
                warnings.append(
                    f"Multiple name matches for {clean!r}; showing first (other IDs: {', '.join(other_ids)})."
                )
            return dict(zip(unit_cols, like_rows[0])), warnings

    # 3. Optional AliasCatalog Romaji/EN alias resolution
    if alias_catalog is not None and hasattr(alias_catalog, "resolve"):
        try:
            resolution = alias_catalog.resolve(clean, prefer_character=True)
        except TypeError:
            resolution = alias_catalog.resolve(clean)

        candidate_ids: list[int] = []
        for raw_id in getattr(resolution, "resolved_unit_ids", ()) or ():
            uid = _positive_int(raw_id)
            if uid is not None and uid not in candidate_ids:
                candidate_ids.append(uid)
        for cand in getattr(resolution, "candidates", ()) or ():
            uid = _positive_int(getattr(cand, "unit_id", None))
            if uid is not None and uid not in candidate_ids:
                candidate_ids.append(uid)

        matched_rows: list[dict[str, Any]] = []
        for uid in candidate_ids:
            row_dict = _fetch_by_id(uid)
            if row_dict is not None:
                matched_rows.append(row_dict)
        if matched_rows:
            if len(matched_rows) > 1:
                other_ids = [str(item["unit_id"]) for item in matched_rows[1:5]]
                warnings.append(
                    f"Alias {clean!r} matched multiple units; showing first (other IDs: {', '.join(other_ids)})."
                )
            return matched_rows[0], warnings

        expanded_terms = getattr(resolution, "expanded_terms", ()) or ()
        if name_cols and expanded_terms:
            for term in expanded_terms:
                term_clean = str(term or "").strip()
                if not term_clean:
                    continue
                pattern = f"%{_escape_like(term_clean)}%"
                like_where = " OR ".join(
                    f"CAST({_quote_ident(col)} AS TEXT) LIKE ? ESCAPE '!'" for col in name_cols
                )
                rows = conn.execute(
                    f'SELECT {select_sql} FROM "unit_data" WHERE {like_where} ORDER BY "unit_id" LIMIT 10',
                    tuple(pattern for _ in name_cols),
                ).fetchall()
                if rows:
                    if len(rows) > 1:
                        other_ids = [str(r[unit_cols.index("unit_id")]) for r in rows[1:5]]
                        warnings.append(
                            f"Alias {clean!r} expanded to {term_clean!r} with multiple matches "
                            f"(other IDs: {', '.join(other_ids)})."
                        )
                    return dict(zip(unit_cols, rows[0])), warnings

    raise DbBrowserQueryError(f"No matching unit found for {clean!r}.")


def _build_skills_sections(
    conn: sqlite3.Connection,
    tables: set[str],
    unit_id: int,
    *,
    cancel_event: Event | None = None,
) -> tuple[list[CharacterMapSection], list[str]]:
    sections: list[CharacterMapSection] = []
    warnings: list[str] = []
    if "unit_skill_data" not in tables or "skill_data" not in tables:
        return sections, warnings

    usd_cols = [col.name for col in _table_columns_info(conn, "unit_skill_data")]
    if "unit_id" not in usd_cols:
        return sections, warnings
    slot_cols = [col for col in usd_cols if _SKILL_SLOT_RE.fullmatch(col)]
    if not slot_cols:
        return sections, warnings

    select_slots = ", ".join(_quote_ident(col) for col in slot_cols)
    usd_rows = conn.execute(
        f'SELECT {select_slots} FROM "unit_skill_data" WHERE "unit_id" = ?',
        (unit_id,),
    ).fetchall()
    if not usd_rows:
        return sections, warnings

    # Ordered list of (slot_label, skill_id, rf_note)
    skill_entries: list[tuple[str, int, str]] = []
    base_skill_ids: list[int] = []
    seen_entry: set[tuple[str, int, str]] = set()
    for row in usd_rows:
        for slot_name, raw_val in zip(slot_cols, row):
            sid = _positive_int(raw_val)
            if sid is None:
                continue
            key = (slot_name, sid, "")
            if key not in seen_entry:
                seen_entry.add(key)
                skill_entries.append(key)
            if sid not in base_skill_ids:
                base_skill_ids.append(sid)

    # Optional unit_skill_data_rf replacement skills
    if "unit_skill_data_rf" in tables and base_skill_ids:
        rf_cols = {col.name for col in _table_columns_info(conn, "unit_skill_data_rf")}
        if {"skill_id", "rf_skill_id"}.issubset(rf_cols):
            rf_select = [
                col for col in ("skill_id", "rf_skill_id", "min_lv", "max_lv") if col in rf_cols
            ]
            rf_rows = _fetch_in_chunks(
                conn,
                "unit_skill_data_rf",
                "skill_id",
                base_skill_ids,
                rf_select,
                cancel_event=cancel_event,
            )
            slot_by_base: dict[int, list[str]] = {}
            for slot_name, sid, _ in skill_entries:
                slot_by_base.setdefault(sid, []).append(slot_name)
            for row in rf_rows:
                item = dict(zip(rf_select, row))
                base_id = _positive_int(item.get("skill_id"))
                rf_id = _positive_int(item.get("rf_skill_id"))
                if base_id is None or rf_id is None:
                    continue
                min_lv = item.get("min_lv")
                max_lv = item.get("max_lv")
                if min_lv is not None or max_lv is not None:
                    note = f"RF of {base_id} (Lv {min_lv}..{max_lv})"
                else:
                    note = f"RF of {base_id}"
                for slot_name in slot_by_base.get(base_id, ("rf_skill",)):
                    key = (f"{slot_name} [RF]", rf_id, note)
                    if key not in seen_entry:
                        seen_entry.add(key)
                        skill_entries.append(key)

    all_skill_ids = list(dict.fromkeys(sid for _, sid, _ in skill_entries))
    if not all_skill_ids:
        return sections, warnings

    skill_cols = [col.name for col in _table_columns_info(conn, "skill_data")]
    if "skill_id" not in skill_cols:
        warnings.append("skill_data is missing skill_id column.")
        return sections, warnings

    # Dynamic action_N discovery sorted numerically by suffix
    action_cols = sorted(
        (col for col in skill_cols if _ACTION_COL_RE.fullmatch(col)),
        key=lambda col: int(col.split("_", 1)[1]),
    )
    fetch_skill_cols = ["skill_id"]
    for optional_col in ("name", "name_jp", "description", "skill_cast_time"):
        if optional_col in skill_cols and optional_col not in fetch_skill_cols:
            fetch_skill_cols.append(optional_col)
    for col in action_cols:
        if col not in fetch_skill_cols:
            fetch_skill_cols.append(col)

    skill_rows_raw = _fetch_in_chunks(
        conn, "skill_data", "skill_id", all_skill_ids, fetch_skill_cols, cancel_event=cancel_event
    )
    skill_by_id: dict[int, list[dict[str, Any]]] = {}
    for row in skill_rows_raw:
        record = dict(zip(fetch_skill_cols, row))
        sid = _positive_int(record.get("skill_id"))
        if sid is not None:
            skill_by_id.setdefault(sid, []).append(record)
            if len(skill_by_id[sid]) == 2:
                warnings.append(f"Multiple skill_data variants for skill_id={sid}.")

    skill_section_rows: list[tuple[str, ...]] = []
    skill_action_links: list[tuple[int, int]] = []
    all_action_ids: list[int] = []
    for slot_name, sid, rf_note in skill_entries:
        for rec in skill_by_id.get(sid) or [{}]:
            name_val = rec.get("name") or rec.get("name_jp") or ""
            desc_val = rec.get("description") or ""
            actions_for_skill: list[int] = []
            for col in action_cols:
                aid = _positive_int(rec.get(col))
                if aid is not None:
                    actions_for_skill.append(aid)
                    skill_action_links.append((sid, aid))
                    if aid not in all_action_ids:
                        all_action_ids.append(aid)
            skill_section_rows.append(
                (
                    slot_name,
                    str(sid),
                    _format_cell_full(name_val),
                    _format_cell_full(desc_val),
                    ", ".join(str(aid) for aid in actions_for_skill),
                    rf_note,
                )
            )

    sections.append(
        CharacterMapSection(
            title="Skills",
            source_table="skill_data",
            columns=("slot", "skill_id", "name", "description", "actions", "rf_note"),
            rows=tuple(skill_section_rows),
        )
    )

    if "skill_action" in tables and all_action_ids:
        sa_cols = [col.name for col in _table_columns_info(conn, "skill_action")]
        if "action_id" in sa_cols:
            preferred = [
                col
                for col in ("action_id", "action_type", "description", "level_up_disp")
                if col in sa_cols
            ]
            if not preferred:
                preferred = sa_cols[:8]
            sa_raw = _fetch_in_chunks(
                conn,
                "skill_action",
                "action_id",
                all_action_ids,
                preferred,
                cancel_event=cancel_event,
            )
            sa_by_id: dict[int, list[dict[str, Any]]] = {}
            for row in sa_raw:
                rec = dict(zip(preferred, row))
                aid = _positive_int(rec.get("action_id"))
                if aid is not None:
                    sa_by_id.setdefault(aid, []).append(rec)
                    if len(sa_by_id[aid]) == 2:
                        warnings.append(f"Multiple skill_action variants for action_id={aid}.")
            action_rows: list[tuple[str, ...]] = []
            for sid, aid in dict.fromkeys(skill_action_links):
                for rec in sa_by_id.get(aid, ()):
                    action_rows.append(
                        (str(sid), *(_format_cell_full(rec.get(col)) for col in preferred))
                    )
            if action_rows:
                sections.append(
                    CharacterMapSection(
                        title="Skill Actions",
                        source_table="skill_action",
                        columns=("skill_id", *preferred),
                        rows=tuple(action_rows),
                    )
                )

    return sections, warnings


def _build_unique_equipment_sections(
    conn: sqlite3.Connection,
    tables: set[str],
    unit_id: int,
    *,
    cancel_event: Event | None = None,
) -> list[CharacterMapSection]:
    sections: list[CharacterMapSection] = []
    link_table = (
        "unit_unique_equip"
        if "unit_unique_equip" in tables
        else ("unit_unique_equipment" if "unit_unique_equipment" in tables else None)
    )
    if link_table is None:
        return sections

    link_cols = [col.name for col in _table_columns_info(conn, link_table)]
    if "unit_id" not in link_cols:
        return sections
    equip_col = (
        "equip_id"
        if "equip_id" in link_cols
        else ("equipment_id" if "equipment_id" in link_cols else None)
    )
    if equip_col is None:
        return sections

    select_link = ", ".join(_quote_ident(col) for col in link_cols)
    link_rows = conn.execute(
        f"SELECT {select_link} FROM {_quote_ident(link_table)} WHERE \"unit_id\" = ?",
        (unit_id,),
    ).fetchall()
    if not link_rows:
        return sections

    equip_col_idx = link_cols.index(equip_col)
    equip_ids = list(
        dict.fromkeys(
            eid
            for row in link_rows
            if (eid := _positive_int(row[equip_col_idx])) is not None
        )
    )
    if not equip_ids:
        return sections

    if "unique_equipment_data" in tables:
        ued_cols = [col.name for col in _table_columns_info(conn, "unique_equipment_data")]
        ued_id_col = (
            "equipment_id"
            if "equipment_id" in ued_cols
            else ("equip_id" if "equip_id" in ued_cols else None)
        )
        if ued_id_col is not None:
            ued_rows = _fetch_in_chunks(
                conn,
                "unique_equipment_data",
                ued_id_col,
                equip_ids,
                ued_cols,
                cancel_event=cancel_event,
            )
            if ued_rows:
                sections.append(
                    CharacterMapSection(
                        title="Unique Equipment",
                        source_table="unique_equipment_data",
                        columns=tuple(ued_cols),
                        rows=tuple(
                            tuple(_format_cell_full(cell) for cell in row) for row in ued_rows
                        ),
                    )
                )
    else:
        sections.append(
            CharacterMapSection(
                title="Unique Equipment",
                source_table=link_table,
                columns=tuple(link_cols),
                rows=tuple(
                    tuple(_format_cell_full(cell) for cell in row) for row in link_rows
                ),
            )
        )

    if "unique_equipment_enhance_rate" in tables:
        rate_cols = [
            col.name for col in _table_columns_info(conn, "unique_equipment_enhance_rate")
        ]
        rate_id_col = (
            "equipment_id"
            if "equipment_id" in rate_cols
            else ("equip_id" if "equip_id" in rate_cols else None)
        )
        if rate_id_col is not None:
            rate_rows = _fetch_in_chunks(
                conn,
                "unique_equipment_enhance_rate",
                rate_id_col,
                equip_ids,
                rate_cols,
                cancel_event=cancel_event,
            )
            if rate_rows:
                sections.append(
                    CharacterMapSection(
                        title="Unique Equipment Enhance Rate",
                        source_table="unique_equipment_enhance_rate",
                        columns=tuple(rate_cols),
                        rows=tuple(
                            tuple(_format_cell_full(cell) for cell in row) for row in rate_rows
                        ),
                    )
                )

    return sections


def _query_simple_unit_section(
    conn: sqlite3.Connection,
    table_name: str,
    title: str,
    unit_id: int,
    *,
    where_col: str = "unit_id",
) -> CharacterMapSection | None:
    cols = [col.name for col in _table_columns_info(conn, table_name)]
    if where_col not in cols:
        return None
    select_sql = ", ".join(_quote_ident(col) for col in cols)
    rows = conn.execute(
        f"SELECT {select_sql} FROM {_quote_ident(table_name)} "
        f"WHERE {_quote_ident(where_col)} = ?",
        (unit_id,),
    ).fetchall()
    if not rows:
        return None
    return CharacterMapSection(
        title=title,
        source_table=table_name,
        columns=tuple(cols),
        rows=tuple(tuple(_format_cell_full(cell) for cell in row) for row in rows),
    )


def build_character_map(
    db_path: Path | str,
    query: str,
    *,
    alias_catalog: Any | None = None,
    cancel_event: Event | None = None,
) -> CharacterMapResult:
    """Aggregate all schema-available character data and references for one unit."""
    with _open_readonly_db(db_path, cancel_event=cancel_event) as (conn, _validated):
        tables = set(_list_ordinary_tables(conn))
        if "unit_data" not in tables:
            raise DbBrowserQueryError("Table 'unit_data' is not present in the active database.")

        unit_cols = tuple(col.name for col in _table_columns_info(conn, "unit_data"))
        if "unit_id" not in unit_cols:
            raise DbBrowserQueryError("Table 'unit_data' is missing the 'unit_id' column.")

        unit_row, warnings = _resolve_unit_row(
            conn, unit_cols, query, alias_catalog=alias_catalog
        )
        unit_id = _positive_int(unit_row.get("unit_id"))
        if unit_id is None:
            raise DbBrowserQueryError("Resolved unit_data record has no valid integer unit_id.")

        unit_name = _format_cell_full(
            unit_row.get("unit_name")
            or unit_row.get("unit_name_jp")
            or unit_row.get("kana")
            or unit_id
        )
        unit_name_jp = _format_cell_full(
            unit_row.get("unit_name_jp") or unit_row.get("unit_name") or ""
        )

        prev_row = conn.execute(
            'SELECT MAX("unit_id") FROM "unit_data" WHERE "unit_id" < ?',
            (unit_id,),
        ).fetchone()
        next_row = conn.execute(
            'SELECT MIN("unit_id") FROM "unit_data" WHERE "unit_id" > ?',
            (unit_id,),
        ).fetchone()
        prev_unit_id = _positive_int(prev_row[0]) if prev_row else None
        next_unit_id = _positive_int(next_row[0]) if next_row else None

        sections: list[CharacterMapSection] = [
            CharacterMapSection(
                title="Basic Info",
                source_table="unit_data",
                columns=unit_cols,
                rows=(tuple(_format_cell_full(unit_row.get(col)) for col in unit_cols),),
            )
        ]

        # Profile (+ optional display override)
        _check_cancel(cancel_event)
        if "unit_profile" in tables:
            sec = _query_simple_unit_section(conn, "unit_profile", "Profile", unit_id)
            if sec is not None:
                sections.append(sec)
        if "unit_profile_display_override" in tables:
            sec = _query_simple_unit_section(
                conn,
                "unit_profile_display_override",
                "Profile Display Override",
                unit_id,
            )
            if sec is not None:
                sections.append(sec)

        # Skills (+ optional RF + skill_data + skill_action)
        _check_cancel(cancel_event)
        skill_sections, skill_warnings = _build_skills_sections(
            conn, tables, unit_id, cancel_event=cancel_event
        )
        sections.extend(skill_sections)
        warnings.extend(skill_warnings)

        # Stories (story_detail + optional chara_story_status)
        _check_cancel(cancel_event)
        if "story_detail" in tables:
            sd_cols = {col.name for col in _table_columns_info(conn, "story_detail")}
            if "requirement_id" in sd_cols:
                sec = _query_simple_unit_section(
                    conn, "story_detail", "Stories", unit_id, where_col="requirement_id"
                )
                if sec is not None:
                    sections.append(sec)
        if "chara_story_status" in tables:
            css_cols = [col.name for col in _table_columns_info(conn, "chara_story_status")]
            select_css = ", ".join(_quote_ident(col) for col in css_cols)
            css_rows: list[tuple[Any, ...]] = []
            if "unit_id" in css_cols:
                css_rows = conn.execute(
                    f'SELECT {select_css} FROM "chara_story_status" WHERE "unit_id" = ?',
                    (unit_id,),
                ).fetchall()
            else:
                chara_cols = sorted(
                    (col for col in css_cols if _CHARA_ID_COL_RE.fullmatch(col)),
                    key=lambda col: int(col.rsplit("_", 1)[1]),
                )
                if chara_cols:
                    chara_ids = [unit_id]
                    if unit_id >= 100_000:
                        chara_ids.append(unit_id // 100)
                    or_parts: list[str] = []
                    css_params: list[int] = []
                    for col in chara_cols:
                        for cid in chara_ids:
                            or_parts.append(f"{_quote_ident(col)} = ?")
                            css_params.append(cid)
                    css_rows = conn.execute(
                        f'SELECT {select_css} FROM "chara_story_status" WHERE '
                        + " OR ".join(or_parts),
                        tuple(css_params),
                    ).fetchall()
            if css_rows:
                sections.append(
                    CharacterMapSection(
                        title="Character Story Status",
                        source_table="chara_story_status",
                        columns=tuple(css_cols),
                        rows=tuple(
                            tuple(_format_cell_full(cell) for cell in row) for row in css_rows
                        ),
                    )
                )

        # Comments
        _check_cancel(cancel_event)
        if "unit_comments" in tables:
            sec = _query_simple_unit_section(conn, "unit_comments", "Comments", unit_id)
            if sec is not None:
                sections.append(sec)

        # Room Comments (plural primary, singular fallback)
        _check_cancel(cancel_event)
        room_table = (
            "room_unit_comments"
            if "room_unit_comments" in tables
            else ("room_unit_comment" if "room_unit_comment" in tables else None)
        )
        if room_table is not None:
            sec = _query_simple_unit_section(conn, room_table, "Room Comments", unit_id)
            if sec is not None:
                sections.append(sec)

        # Unique Equipment
        _check_cancel(cancel_event)
        sections.extend(
            _build_unique_equipment_sections(conn, tables, unit_id, cancel_event=cancel_event)
        )

        # Related tables across DB
        _check_cancel(cancel_event)
        related_tables = _find_value_references_conn(
            conn,
            "unit_id",
            str(unit_id),
            exclude_table="unit_data",
            cancel_event=cancel_event,
        )

        return CharacterMapResult(
            unit_id=unit_id,
            unit_name=unit_name,
            unit_name_jp=unit_name_jp,
            sections=tuple(sections),
            related_tables=related_tables,
            warnings=tuple(warnings),
            prev_unit_id=prev_unit_id,
            next_unit_id=next_unit_id,
        )


__all__ = [
    "DEFAULT_PAGE_SIZE",
    "DEFAULT_PROGRESS_TICK_LIMIT",
    "MAX_CELL_PREVIEW_CHARS",
    "MAX_CSV_EXPORT_ROWS",
    "MAX_SQL_CONSOLE_ROWS",
    "MAX_SQL_HISTORY",
    "PAGE_SIZE_CHOICES",
    "CharacterMapResult",
    "CharacterMapSection",
    "DbBrowserCancelled",
    "DbBrowserQueryError",
    "DbOverview",
    "GlobalSearchHit",
    "SqlQueryResult",
    "TableColumnSchema",
    "TablePageResult",
    "TableSchemaInfo",
    "TableSummary",
    "ValueReferenceHit",
    "build_character_map",
    "execute_readonly_sql",
    "export_rows_to_csv",
    "export_table_query_to_csv",
    "find_value_references",
    "get_table_schema",
    "global_search_tables",
    "inspect_database_overview",
    "parse_column_filter_clause",
    "parse_column_filter_text",
    "query_table_page",
]
