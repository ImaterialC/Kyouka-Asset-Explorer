# `src/cdn_explorer_tree.py` — 2865L | 111.0 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:d5ece54cfd1c
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `CdnExplorerTree` [4-6]

## Context
- **Imports:** `__future__`, `logging`, `re`, `threading`, `collections`, `dataclasses`, `pathlib`, `typing`, `.alias_catalog`, `.glossary`, `.intent_resolver`, `.metadata_asset_links`, `.path_safety`
- **Classes (10):**
  - `ExplorerTarget` L446-566 [2]
  - `ExplorerGroupClassification` L569-581 [2]
  - `ExplorerNode` L742-756 [2]
  - `ExplorerSelectionSummary` L759-769 [2]
  - `ExplorerSelectionStats` L772-789 [2]
  - `ExplorerItemRow` L792-798 [2]
  - `ExplorerItemPage` L801-838 [2]
  - (+3 more)

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-445.py.txt`](01_L1-445.py.txt) | 1-445 | 15.7 | module: `format_bytes`..`_derive_local_rel_path` (7) |
| 2 | [`02_L446-879.py.txt`](02_L446-879.py.txt) | 446-879 | 14.1 | module: `create`..`is_filtered` (15) |
| 3 | [`03_L880-1328.py.txt`](03_L880-1328.py.txt) | 880-1328 | 17.8 | module: `build_explorer_handoff_plan`..`_match_explorer_glossary_terms` (10) |
| 4 | [`04_L1329-1832.py.txt`](04_L1329-1832.py.txt) | 1329-1832 | 20.8 | CdnExplorerTree: `__init__`..`get_node` (11) |
| 5 | [`05_L1833-2347.py.txt`](05_L1833-2347.py.txt) | 1833-2347 | 20.7 | CdnExplorerTree: `is_folder`..`_ordered_folder_leaf_ids` (25) |
| 6 | [`06_L2348-2865.py.txt`](06_L2348-2865.py.txt) | 2348-2865 | 22.0 | CdnExplorerTree: `get_item_page`..`filter_tree` (5) |

## Symbols

### `module`
- `format_bytes` 311-318 [1]
- `_normalize_posix_rel` 321-325 [1]
- `_is_cdb_or_sig_path` 328-334 [1]
- `_is_target_cdb` 337-342 [1]
- `icon_key_for_target` 345-361 [1]
- `_compact_count_text` 364-370 [1]
- `_derive_local_rel_path` 373-443 [1]
- `_prefix_matches` 584-592 [2]
- `_extract_catchall_subgroup` 595-610 [2]
- `_extract_event_subgroup` 613-645 [2]
- `classify_explorer_group` 648-739 [2]
- `build_explorer_handoff_plan` 880-936 [3]
- `explorer_target_to_metadata_match` 939-967 [3]
- `_manifest_root_key` 970-976 [3]
- `_build_intent_banner` 979-1063 [3]
- `_leaf_matches_what` 1066-1111 [3]
- `_leaf_matches_who_patterns` 1114-1185 [3]
- `_leaf_matches_event_patterns` 1188-1234 [3]
- `_matches_cdn_prefixes` 1237-1248 [3]
- `_build_alias_banner` 1251-1287 [3]
- `_match_explorer_glossary_terms` 1290-1326 [3]

### `class ExplorerTarget` (446-566) [2]
- `create` 462-525 [2]
- `from_manifest_item` 527-566 [2]

### `class ExplorerGroupClassification` (569-581) [2]

### `class ExplorerNode` (742-756) [2]

### `class ExplorerSelectionSummary` (759-769) [2]

### `class ExplorerSelectionStats` (772-789) [2]
- prop `standard_selected_count` 783-785 [2]
- prop `standard_selected_bytes` 787-789 [2]

### `class ExplorerItemRow` (792-798) [2]

### `class ExplorerItemPage` (801-838) [2]
- prop `page_count` 814-818 [2]
- prop `page_index` 820-822 [2]
- prop `start_display` 824-826 [2]
- prop `end_display` 828-830 [2]
- prop `has_prev` 832-834 [2]
- prop `has_next` 836-838 [2]

### `class ExplorerFilterResult` (841-865) [2]
- prop `is_filtered` 859-865 [2]

### `class ExplorerHandoffPlan` (868-877) [2]

### `class CdnExplorerTree` (1329-2838) [4-6]
- `__init__` 1332-1528 [4]
  - `_path_sort_key` 1471-1480 [4]
- prop `top_folder_id` 1530-1532 [4]
- prop `folder_count` 1534-1536 [4]
- prop `truth_version` 1538-1540 [4]
- prop `manifest_count` 1542-1544 [4]
- prop `root_ids` 1546-1548 [4]
- prop `total_file_count` 1550-1552 [4]
- prop `total_bytes` 1554-1556 [4]
- `from_targets` 1558-1789 [4]
- `from_manifests` 1791-1828 [4]
- `get_node` 1830-1831 [4]
- `is_folder` 1833-1835 [5]
- `folder_children` 1837-1847 [5]
- `folder_parent` 1849-1850 [5]
- `folder_path` 1852-1853 [5]
- `iter_folder_ids` 1855-1856 [5]
- `nearest_existing_folder` 1858-1863 [5]
- `qualified_folder_label` 1865-1869 [5]
- `get_children` 1871-1882 [5]
- `get_ancestors` 1884-1890 [5]
- `_leaf_in_folder` 1892-1898 [5]
- `_active_descendant_leaves` 1900-1918 [5]
- `_build_scope_maps` 1920-1946 [5]
- `_resolve_scope_maps` 1948-1961 [5]
- `_set_leaf_checked` 1963-2001 [5]
- `_set_leaves_checked_batch` 2003-2069 [5]
- `item_count` 2071-2084 [5]
- `get_check_state` 2086-2113 [5]
- `toggle_node` 2115-2149 [5]
- `clear_selection` 2151-2165 [5]
- `get_checked_leaf_ids` 2167-2169 [5]
- `restore_checked_leaf_ids` 2171-2173 [5]
- `get_selection_stats` 2175-2196 [5]
- `get_selected_targets` 2198-2213 [5]
- `get_selection_summary` 2215-2239 [5]
- `_ordered_folder_leaf_ids` 2241-2346 [5]
- `get_item_page` 2348-2407 [6]
- `format_node_label` 2409-2421 [6]
- `format_node_count_size` 2423-2437 [6]
- `format_folder_compact_count` 2439-2452 [6]
- `filter_tree` 2454-2838 [6]
