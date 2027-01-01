# `src/cdb_anchor_map.py` — 2458L | 105.6 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:6de72143cc47
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `csv`, `hashlib`, `itertools`, `json`, `os`, `sqlite3`, `stat`, `tempfile`, `collections`, `contextlib`, `dataclasses`, `datetime`, `pathlib`, `typing`, `.`, `.cdb_adapter_anchors`, `.cdb_anchor_specs`, `.cdb_base_anchors`, `.cdb_export_anchors`, `.cdb_full_extract`, `.cdb_skill_anchors`, `.coneshell_v3`, `.translation_export`
- **Classes (3):**
  - `_TableSchema` L288-296 [1]
  - `_SchemaIndex` L331-357 [1]
  - `_Pass1SpecMatch` L941-948 [3]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-443.py.txt`](01_L1-443.py.txt) | 1-443 | 15.5 | module: `_normalize_anchor_scalar`..`_match_composite_primary` (16) |
| 2 | [`02_L444-937.py.txt`](02_L444-937.py.txt) | 444-937 | 23.2 | module: `_match_table_candidate`..`_hash_mapped_table_content` (3) |
| 3 | [`03_L938-1420.py.txt`](03_L938-1420.py.txt) | 938-1420 | 20.4 | module: `_match_spec`..`_validate_export_dir` (7) |
| 4 | [`04_L1421-1910.py.txt`](04_L1421-1910.py.txt) | 1421-1910 | 21.0 | module: `resolve_default_cdb_export_dir`..`_export_categories_from_sqlite` (5) |
| 5 | [`05_L1911-2458.py.txt`](05_L1911-2458.py.txt) | 1911-2458 | 25.5 | module: `export_cdb_nonstory_texts`..`format_cdb_export_summary` (2) |

## Symbols

### `module`
- `_normalize_anchor_scalar` 155-162 [1]
- `anchor_digest_value` 165-168 [1]
- `anchor_digest` 171-174 [1]
- `anchor_digest_composite` 177-181 [1]
- `anchor_digest_str_key` 184-198 [1]
- `_group_logical_tables_by_category` 201-210 [1]
- `_canonical_pk_columns` 213-241 [1]
- `_quote_ident` 244-245 [1]
- `_is_int_type` 248-249 [1]
- `_is_text_type` 252-254 [1]
- `_open_readonly_sqlite` 257-285 [1]
  - `_bounded_progress` 274-276 [1]
- `_load_v1_schemas` 299-328 [1]
- `_match_composite_text_winners` 360-400 [1]
- `_match_composite_primary` 403-441 [1]
- `_match_table_candidate` 444-866 [2]
- `_unmapped_column_census` 869-880 [2]
- `_hash_mapped_table_content` 883-935 [2]
- `_match_spec` 951-991 [3]
- `_classify_copy_layout` 994-1044 [3]
- `resolve_cdb_anchor_map` 1047-1367 [3]
- `_normalize_categories` 1370-1393 [3]
- `_normalize_export_format` 1396-1403 [3]
- `_formats_for_mode` 1406-1409 [3]
- `_validate_export_dir` 1412-1418 [3]
- `resolve_default_cdb_export_dir` 1421-1466 [4]
- `_load_unit_names` 1469-1494 [4]
- `_promote_staged_outputs` 1497-1584 [4]
- `_stage_categories_from_sqlite` 1587-1881 [4]
- `_export_categories_from_sqlite` 1884-1908 [4]
- `export_cdb_nonstory_texts` 1911-2357 [5]
- `format_cdb_export_summary` 2360-2429 [5]

### `class _TableSchema` (288-296) [1]

### `class _SchemaIndex` (331-357) [1]
- `__init__` 334-341 [1]
- `candidates` 343-357 [1]

### `class _Pass1SpecMatch` (941-948) [3]
