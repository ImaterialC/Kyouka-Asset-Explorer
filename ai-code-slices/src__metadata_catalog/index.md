# `src/metadata_catalog.py` — 2593L | 101.0 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:4ca9ec33692f
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `MetadataCatalog` [2-6]

## Context
- **Imports:** `__future__`, `hashlib`, `re`, `sqlite3`, `collections`, `dataclasses`, `typing`, `.alias_catalog`, `.mdb`, `.translation_export`
- **Classes (6):**
  - `MetadataGroup` L33-40 [1]
  - `MetadataAuditEntry` L43-52 [1]
  - `MetadataAudit` L55-78 [1]
  - `MetadataSearchResult` L81-88 [1]
  - `MetadataSearchResults(list)` L91-101 [1]
  - `MetadataCatalog` L492-2577 [2-6]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-438.py.txt`](01_L1-438.py.txt) | 1-438 | 11.0 | module: `missing_required`..`_parse_ascii_int` (8) |
| 2 | [`02_L439-882.py.txt`](02_L439-882.py.txt) | 439-882 | 18.3 | module: `validate_metadata_connection`..`_resolve_tables` (14) |
| 3 | [`03_L883-1347.py.txt`](03_L883-1347.py.txt) | 883-1347 | 19.7 | MetadataCatalog: `list_units`..`_query_table_for_term` (5) |
| 4 | [`04_L1348-1828.py.txt`](04_L1348-1828.py.txt) | 1348-1828 | 20.4 | MetadataCatalog: `_query_table_for_unit_ids`..`_skill_action_level_analysis` (5) |
| 5 | [`05_L1829-2278.py.txt`](05_L1829-2278.py.txt) | 1829-2278 | 19.7 | MetadataCatalog: `_search_unit_skills` |
| 6 | [`06_L2279-2593.py.txt`](06_L2279-2593.py.txt) | 2279-2593 | 11.9 | MetadataCatalog: `story_id_type`..`_record_preview` (8) |

## Symbols

### `module`
- `_quote_identifier` 409-411 [1]
- `_as_text` 414-419 [1]
- `_present_any` 422-423 [1]
- `_parse_ascii_int` 426-436 [1]
- `validate_metadata_connection` 439-489 [2]

### `class MetadataGroup` (33-40) [1]

### `class MetadataAuditEntry` (43-52) [1]

### `class MetadataAudit` (55-78) [1]
- prop `missing_required` 60-66 [1]
- prop `warnings` 68-74 [1]
- prop `is_complete` 76-78 [1]

### `class MetadataSearchResult` (81-88) [1]

### `class MetadataSearchResults` (91-101) [1]
- `__init__` 94-101 [1]

### `class MetadataCatalog` (492-2577) [2-6]
- `clear_japanese_text_cache` 500-504 [2]
- `__init__` 506-517 [2]
- `get_alias_catalog` 519-528 [2]
- `_table_names` 530-535 [2]
- `_comment_field_candidates` 537-566 [2]
- `_japanese_text_fields_by_table` 568-629 [2]
- `japanese_text_field_inventory` 631-649 [2]
- `iter_japanese_text_entries` 651-732 [2]
- `_columns` 734-751 [2]
- `audit` 753-803 [2]
- `table_inventory` 805-823 [2]
- `comment_field_inventory` 825-859 [2]
- `_resolve_tables` 861-881 [2]
- `list_units` 883-931 [3]
- `_search_unit_records` 933-1203 [3]
  - `_append_table_rows` 985-1076 [3]
- `_escape_like_pattern` 1205-1208 [3]
- `_result_identity` 1210-1221 [3]
- `_query_table_for_term` 1223-1346 [3]
  - `_row_to_result` 1256-1271 [3]
- `_query_table_for_unit_ids` 1348-1395 [4]
- `_query_suggested_table_rows` 1397-1443 [4]
- `search` 1445-1726 [4]
  - `_append_skill_alias_hits` 1544-1564 [4]
  - `_append_unique` 1610-1634 [4]
- `_display_number` 1728-1733 [4]
- `_skill_action_level_analysis` 1735-1827 [4]
- `_search_unit_skills` 1829-2277 [5]
  - `fetch_rows` 1852-1874 [5]
  - `slot_sort_key` 2057-2080 [5]
  - `reference_order` 2147-2149 [5]
- `story_id_type` 2279-2284 [6]
- `_related_row` 2286-2316 [6]
- `_related_rows` 2318-2360 [6]
- `_unit_asset_annotations` 2362-2434 [6]
- `_story_annotations` 2436-2524 [6]
- `_record_key` 2526-2554 [6]
- `_record_title` 2556-2562 [6]
- `_record_preview` 2564-2577 [6]
