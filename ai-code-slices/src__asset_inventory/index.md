# `src/asset_inventory.py` — 1434L | 63.0 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:5cbe41ffac68
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `AssetInventory` [1-3]

## Context
- **Imports:** `__future__`, `hashlib`, `re`, `sqlite3`, `collections`, `contextlib`, `dataclasses`, `datetime`, `pathlib`, `.path_safety`, `.translation_export`
- **Classes (4):**
  - `UnityTextField` L51-56 [1]
  - `UnityObjectRecord` L59-77 [1]
  - `AssetInventoryStats` L80-84 [1]
  - `AssetInventory` L138-1403 [1-3]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-470.py.txt`](01_L1-470.py.txt) | 1-470 | 20.4 | module: `_bounded_inventory_field_path`..`_initialize` (7) |
| 2 | [`02_L471-964.py.txt`](02_L471-964.py.txt) | 471-964 | 20.6 | AssetInventory: `_record_values`..`search_objects` (7) |
| 3 | [`03_L965-1434.py.txt`](03_L965-1434.py.txt) | 965-1434 | 21.9 | AssetInventory: `list_bundle_objects`..`update_bundle_local_paths` (7) |

## Symbols

### `module`
- `_bounded_inventory_field_path` 25-34 [1]
- `_iter_cursor_batches` 37-48 [1]
- `_local_file_integrity` 87-135 [1]
- `update_bundle_local_paths` 1406-1422 [3]

### `class UnityTextField` (51-56) [1]

### `class UnityObjectRecord` (59-77) [1]

### `class AssetInventoryStats` (80-84) [1]

### `class AssetInventory` (138-1403) [1-3]
- `__init__` 146-149 [1]
- `_connect` 151-156 [1]
- `_connection` 158-165 [1]
- `_initialize` 167-469 [1]
- `_record_values` 471-532 [2]
- `_record_texts` 534-569 [2]
- `_derive_bundle_scan_status` 571-590 [2]
- `index_bundle` 592-776 [2]
- `contains_bundle` 778-824 [2]
- `has_current_text_scan` 826-894 [2]
- `search_objects` 896-963 [2]
- `list_bundle_objects` 965-1001 [3]
- `search_japanese_text` 1003-1037 [3]
- `iter_japanese_text_entries` 1039-1132 [3]
- `find_object_identifier_matches` 1134-1326 [3]
- `find_exact_japanese_texts` 1328-1390 [3]
- `stats` 1392-1403 [3]
