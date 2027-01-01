# `src/cdb_full_extract.py` — 1882L | 76.6 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:1fe8ea496f37
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `csv`, `hashlib`, `heapq`, `itertools`, `json`, `math`, `os`, `sqlite3`, `stat`, `struct`, `tempfile`, `time`, `collections`, `contextlib`, `dataclasses`, `datetime`, `pathlib`, `typing`, `.`, `.coneshell_v3`, `.translation_export`
- **Classes (5):**
  - `DiscoveredTable` L333-366 [1]
  - `DiscoveryResult` L369-389 [1]
  - `CanonicalTableGroup` L392-399 [1]
  - `DedupResult` L402-426 [1]
  - `_TableStage2Profile` L660-668 [2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-455.py.txt`](01_L1-455.py.txt) | 1-455 | 15.2 | module: `normalize_export_scope`..`_confirm_column_has_jp` (18) |
| 2 | [`02_L456-951.py.txt`](02_L456-951.py.txt) | 456-951 | 19.4 | module: `discover_jp_tables`..`_iter_sorted_canonical_rows` (10) |
| 3 | [`03_L952-1436.py.txt`](03_L952-1436.py.txt) | 952-1436 | 21.6 | module: `_sorted_tables_equal`..`_iter_table_export_rows` (5) |
| 4 | [`04_L1437-1882.py.txt`](04_L1437-1882.py.txt) | 1437-1882 | 20.4 | module: `stage_cdb_jp_texts` |

## Symbols

### `module`
- `normalize_export_scope` 99-111 [1]
- `export_stem_for_scope` 114-121 [1]
- `_quote_ident` 124-125 [1]
- `_normalize_sqlite_affinity` 128-139 [1]
- `_canonical_cell` 142-160 [1]
- `_encode_canonical_cell` 163-183 [1]
- `_encode_canonical_row` 186-187 [1]
- `_decode_canonical_row` 190-223 [1]
- `_escape_entry_id_part` 226-228 [1]
- `_canonical_pk_scalar_json` 231-245 [1]
- `_format_pk_tokens` 248-265 [1]
- `_resolve_rowid_alias` 268-274 [1]
- `_sanitize_no_jp` 277-293 [1]
- `_open_readonly_sqlite` 296-330 [1]
  - `_bounded_progress` 314-316 [1]
- `_confirm_column_has_jp` 429-453 [1]
- `discover_jp_tables` 456-657 [2]
- `_compute_stage2_profile` 671-732 [2]
- `_pk_ordered_col_order` 735-778 [2]
- `_streaming_pk_tables_equal` 781-829 [2]
- `_read_sorted_run` 832-846 [2]
- `_write_sorted_run` 849-860 [2]
- `_merge_sorted_runs_bounded` 863-897 [2]
  - `merge_batch` 870-873 [2]
- `_bounded_encoded_row` 900-904 [2]
- `_sorted_encoded_rows` 907-935 [2]
- `_iter_sorted_canonical_rows` 938-949 [2]
- `_sorted_tables_equal` 952-975 [3]
- `_class_is_uniform_per_row` 978-1001 [3]
- `_build_non_pk_column_permutations` 1004-1036 [3]
- `deduplicate_jp_tables` 1039-1362 [3]
- `_iter_table_export_rows` 1365-1434 [3]
  - `keyed_rows` 1383-1386 [3]
  - `_consume_group` 1388-1398 [3]
- `stage_cdb_jp_texts` 1437-1857 [4]

### `class DiscoveredTable` (333-366) [1]
- prop `col_count` 350-352 [1]
- prop `pk_arity` 354-356 [1]
- prop `structural_bucket_key` 358-366 [1]

### `class DiscoveryResult` (369-389) [1]

### `class CanonicalTableGroup` (392-399) [1]

### `class DedupResult` (402-426) [1]

### `class _TableStage2Profile` (660-668) [2]
