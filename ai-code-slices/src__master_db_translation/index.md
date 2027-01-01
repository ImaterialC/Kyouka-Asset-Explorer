# `src/master_db_translation.py` — 1038L | 40.5 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:b78046c3d894
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `hashlib`, `itertools`, `json`, `os`, `re`, `stat`, `collections`, `dataclasses`, `pathlib`, `threading`, `typing`, `.mdb`, `.metadata_catalog`, `.translation_export`
- **Classes (2):**
  - `UnitExportCancelled(RuntimeError)` L359-360 [1]
  - `UnitJsonlExportReport` L363-373 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-512.py.txt`](01_L1-512.py.txt) | 1-512 | 19.0 | module: `_columns`..`_build_row_title` (19) |
| 2 | [`02_L513-1038.py.txt`](02_L513-1038.py.txt) | 513-1038 | 21.5 | module: `_emit_table_rows`..`export_unit_translation_jsonl` (5) |

## Symbols

### `module`
- `_columns` 33-34 [1]
- `_id_from_key` 37-42 [1]
- `_positive_id` 45-50 [1]
- `_skill_links` 53-187 [1]
- `_enemy_parameter_matches` 190-231 [1]
- `_category_tables` 234-262 [1]
- `iter_category_translation_entries` 265-342 [1]
- `_check_unit_cancel` 376-378 [1]
- `_validate_unit_id` 381-384 [1]
- `_is_db_redirect` 387-397 [1]
- `_validate_readonly_db_path` 400-415 [1]
- `_quote_ident` 418-419 [1]
- `_is_blob_col` 422-423 [1]
- `_is_text_like_col` 426-432 [1]
- `_pk_columns` 435-440 [1]
- `_order_by_clause` 443-454 [1]
- `_key_component` 457-470 [1]
- `_build_record_key` 473-495 [1]
- `_build_row_title` 498-510 [1]
- `_emit_table_rows` 513-610 [2]
- `_emit_chunked_id_rows` 613-649 [2]
- `_lookup_unit_name` 652-677 [2]
- `iter_unit_translation_entries` 680-960 [2]
- `export_unit_translation_jsonl` 963-1038 [2]
  - `_tracked_stream` 988-1000 [2]

### `class UnitExportCancelled` (359-360) [1]

### `class UnitJsonlExportReport` (363-373) [1]
