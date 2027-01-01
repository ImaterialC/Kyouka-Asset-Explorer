# `src/monobehaviour_extractors.py` — 2507L | 88.2 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:ee63b4a3272f
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `extract_monobehaviour_structures` [4-5]

## Context
- **Imports:** `__future__`, `hashlib`, `json`, `math`, `os`, `re`, `uuid`, `collections`, `dataclasses`, `pathlib`, `typing`, `.bundle_content_index`, `.cli_json_reports`, `.raw_cleanup`, `.config`, `.derivative_layout`, `.path_safety`, `.translation_export`, `.unity_text`
- **Classes (11):**
  - `UiComponentTextResult` L124-131 [1]
  - `HierarchyResolution` L134-144 [1]
  - `_GameObjectHierarchyNode` L147-151 [1]
  - `_TransformHierarchyNode` L154-157 [1]
  - `ConstTextExtractionResult` L160-173 [1]
  - `SubtitleExtractionResult` L176-186 [1]
  - `LipSyncOthersExtractionResult` L189-202 [1]
  - (+4 more)

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-466.py.txt`](01_L1-466.py.txt) | 1-466 | 13.5 | module: `_path_key`..`_split_compound_ext` (16) |
| 2 | [`02_L467-934.py.txt`](02_L467-934.py.txt) | 467-934 | 16.3 | module: `_monobehaviour_rel_location`..`_matches_consttext_data_array` (20) |
| 3 | [`03_L935-1458.py.txt`](03_L935-1458.py.txt) | 935-1458 | 18.0 | module: `extract_consttext_records`..`_derive_prospective_uiatlas_meta` (7) |
| 4 | [`04_L1459-2032.py.txt`](04_L1459-2032.py.txt) | 1459-2032 | 21.2 | module: `_build_uiatlas_payload`..`extract_monobehaviour_structures` (5) |
| 5 | [`05_L2033-2507.py.txt`](05_L2033-2507.py.txt) | 2033-2507 | 19.2 | cont: `extract_monobehaviour_structures` |

## Symbols

### `module`
- `_path_key` 231-235 [1]
- `_emit_log` 238-251 [1]
- `_sanitize_filename` 254-256 [1]
- `_bounded_str` 259-262 [1]
- `_safe_int` 265-271 [1]
- `_safe_float` 274-283 [1]
- `_mapping_or_attr` 286-289 [1]
- `_object_sf_name` 292-296 [1]
- `_object_path_id` 299-300 [1]
- `_object_container` 303-311 [1]
- `_pptr_key` 314-327 [1]
- `_read_typetree_safe` 330-341 [1]
- `_read_texture_info` 344-375 [1]
- `_read_linked_material_meta` 378-422 [1]
- `_read_linked_gameobject_meta` 425-447 [1]
- `_split_compound_ext` 450-464 [1]
- `_monobehaviour_rel_location` 467-496 [2]
- `_resolve_monobehaviour_target_path` 499-543 [2]
- `_write_json_atomic` 546-556 [2]
- `_is_uiatlas_enabled` 559-569 [2]
- `_is_subtitle_enabled` 572-582 [2]
- `_is_consttext_enabled` 585-593 [2]
- `_is_uitext_enabled` 596-604 [2]
- `_is_lipsyncothers_enabled` 607-615 [2]
- `classify_ui_text_component` 618-633 [2]
- `extract_ui_component_texts` 636-702 [2]
  - `_record` 648-660 [2]
- `_sf_pptr_key` 705-719 [2]
- `_sanitize_hierarchy_segment` 722-724 [2]
- `_matches_consttext_data_array` 922-932 [2]
- `extract_consttext_records` 935-1037 [3]
- `extract_lipsyncothers_records` 1040-1210 [3]
- `extract_subtitle_records` 1213-1277 [3]
- `_matches_subtitle_record_list` 1280-1293 [3]
- `_peek_object_name` 1296-1303 [3]
- `_collect_sorted_uiatlas_sprites` 1306-1366 [3]
- `_derive_prospective_uiatlas_meta` 1369-1456 [3]
- `_build_uiatlas_payload` 1459-1597 [4]
- `_build_consttext_payload` 1600-1656 [4]
- `_build_lipsyncothers_payload` 1659-1718 [4]
- `_build_subtitle_payload` 1721-1779 [4]
- `extract_monobehaviour_structures` 1782-2471 [4-5]
  - `_ensure_textures_loaded` 1850-1859 [4]

### `class UiComponentTextResult` (124-131) [1]

### `class HierarchyResolution` (134-144) [1]

### `class _GameObjectHierarchyNode` (147-151) [1]

### `class _TransformHierarchyNode` (154-157) [1]

### `class ConstTextExtractionResult` (160-173) [1]

### `class SubtitleExtractionResult` (176-186) [1]

### `class LipSyncOthersExtractionResult` (189-202) [1]

### `class _TextureInfo` (205-212) [1]

### `class _LinkedObjectMeta` (215-219) [1]

### `class _PendingMonoBehaviourOutput` (222-228) [1]

### `class UnityHierarchyResolver` (727-919) [2]
- `__init__` 730-739 [2]
- `register_object` 741-753 [2]
- `clear` 755-762 [2]
- `_read_transform` 764-785 [2]
- `_ensure_transform_index` 787-792 [2]
- `_read_gameobject` 794-835 [2]
- `resolve_component_hierarchy` 837-919 [2]
