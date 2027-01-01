# `src/db_browser.py` — 1848L | 65.5 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:977ee62ff39c
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `csv`, `math`, `os`, `re`, `sqlite3`, `stat`, `time`, `collections`, `contextlib`, `dataclasses`, `pathlib`, `threading`, `typing`, `.config`, `.path_safety`, `.translation_export`
- **Classes (12):**
  - `DbBrowserCancelled(RuntimeError)` L70-71 [1]
  - `DbBrowserQueryError(ValueError)` L74-75 [1]
  - `TableSummary` L78-82 [1]
  - `DbOverview` L85-92 [1]
  - `TableColumnSchema` L95-102 [1]
  - `TableSchemaInfo` L105-110 [1]
  - `TablePageResult` L113-125 [1]
  - (+5 more)

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-452.py.txt`](01_L1-452.py.txt) | 1-452 | 13.6 | module: `_check_cancel`..`parse_column_filter_text` (19) |
| 2 | [`02_L453-876.py.txt`](02_L453-876.py.txt) | 453-876 | 16.6 | module: `parse_column_filter_clause`..`export_rows_to_csv` (10) |
| 3 | [`03_L877-1302.py.txt`](03_L877-1302.py.txt) | 877-1302 | 15.5 | module: `_find_value_references_conn`..`_resolve_unit_row` (7) |
| 4 | [`04_L1303-1848.py.txt`](04_L1303-1848.py.txt) | 1303-1848 | 19.8 | module: `_build_skills_sections`..`build_character_map` (4) |

## Symbols

### `module`
- `_check_cancel` 170-172 [1]
- `_validate_db_path` 175-191 [1]
- `_readonly_authorizer` 194-214 [1]
- `_open_readonly_db` 217-271 [1]
  - `_progress` 235-245 [1]
- `_quote_ident` 274-275 [1]
- `_escape_like` 278-279 [1]
- `_is_blob_type` 282-283 [1]
- `_is_int_affinity` 286-287 [1]
- `_is_real_affinity` 290-292 [1]
- `_parse_int_strict` 295-308 [1]
- `_parse_number` 311-324 [1]
- `_positive_int` 327-332 [1]
- `_format_cell_full` 335-340 [1]
- `_csv_safe_cell` 343-351 [1]
- `_format_cell_preview` 354-358 [1]
- `_list_ordinary_tables` 361-367 [1]
- `_resolve_table_name` 370-381 [1]
- `_table_columns_info` 384-399 [1]
- `parse_column_filter_text` 402-450 [1]
- `parse_column_filter_clause` 453-504 [2]
- `_normalize_column_filters` 507-529 [2]
- `_exact_value_predicate` 532-544 [2]
- `_build_table_where` 547-584 [2]
- `_build_order_by` 587-614 [2]
- `inspect_database_overview` 617-647 [2]
- `get_table_schema` 650-672 [2]
- `query_table_page` 675-772 [2]
- `export_table_query_to_csv` 775-844 [2]
- `export_rows_to_csv` 847-874 [2]
- `_find_value_references_conn` 877-926 [3]
- `find_value_references` 929-947 [3]
- `global_search_tables` 950-1003 [3]
- `_validate_single_sql_statement` 1006-1097 [3]
- `execute_readonly_sql` 1100-1151 [3]
- `_fetch_in_chunks` 1154-1181 [3]
- `_resolve_unit_row` 1184-1300 [3]
  - `_fetch_by_id` 1199-1204 [3]
- `_build_skills_sections` 1303-1493 [4]
- `_build_unique_equipment_sections` 1496-1611 [4]
- `_query_simple_unit_section` 1614-1638 [4]
- `build_character_map` 1641-1814 [4]

### `class DbBrowserCancelled` (70-71) [1]

### `class DbBrowserQueryError` (74-75) [1]

### `class TableSummary` (78-82) [1]

### `class DbOverview` (85-92) [1]

### `class TableColumnSchema` (95-102) [1]

### `class TableSchemaInfo` (105-110) [1]

### `class TablePageResult` (113-125) [1]

### `class ValueReferenceHit` (128-132) [1]

### `class GlobalSearchHit` (135-138) [1]

### `class SqlQueryResult` (141-147) [1]

### `class CharacterMapSection` (150-155) [1]

### `class CharacterMapResult` (158-167) [1]
