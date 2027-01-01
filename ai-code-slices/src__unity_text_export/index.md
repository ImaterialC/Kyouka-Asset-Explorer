# `src/unity_text_export.py` — 1798L | 77.6 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:3afbccfc30d9
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `export_unity_bundle_texts` [2-4]

## Context
- **Imports:** `__future__`, `csv`, `gc`, `hashlib`, `json`, `os`, `stat`, `tempfile`, `collections`, `dataclasses`, `datetime`, `pathlib`, `typing`, `.`, `.asset_bundle`, `.bundle_content_index`, `.cdb_full_extract`, `.coneshell_v3`, `.monobehaviour_extractors`, `.story_deserializer`, `.translation_export`, `.typetree_provider`, `.unity_text`
- **Classes (6):**
  - `UnityExportLimits` L102-130 [1]
  - `_InputBudgetExceeded(Exception)` L133-134 [1]
  - `_ExportWriterError(Exception)` L137-138 [1]
  - `_PromotionRollbackError(Exception)` L141-147 [1]
  - `_BundleDiscoveryResult` L150-158 [1]
  - `_StreamingExportWriters` L329-424 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-426.py.txt`](01_L1-426.py.txt) | 1-426 | 14.6 | module: `__post_init__`..`abort` (13) |
| 2 | [`02_L427-914.py.txt`](02_L427-914.py.txt) | 427-914 | 18.6 | module: `_discover_unity_bundles`..`export_unity_bundle_texts` (3) |
| 3 | [`03_L915-1356.py.txt`](03_L915-1356.py.txt) | 915-1356 | 23.6 | cont: `export_unity_bundle_texts` |
| 4 | [`04_L1357-1798.py.txt`](04_L1357-1798.py.txt) | 1357-1798 | 20.7 | def export_unity_bundle_texts: `format_unity_export_summary` |

## Symbols

### `module`
- `_value` 161-164 [1]
- `_canonical_entry_id` 167-186 [1]
- `_check_non_unity_extension` 189-199 [1]
- `_hash_bundle_file` 202-221 [1]
- `_create_stage_file` 224-232 [1]
- `_promote_staged_outputs` 235-326 [1]
- `_discover_unity_bundles` 427-599 [2]
  - `_note_skip` 450-453 [2]
- `_requested_formats` 602-610 [2]
- `export_unity_bundle_texts` 613-1745 [2-4]
  - `_base_failed_report` 651-709 [2]
  - `_emit_row` 845-913 [2]
  - `_next_occurrence` 957-961 [3]
- `format_unity_export_summary` 1748-1788 [4]

### `class UnityExportLimits` (102-130) [1]
- `__post_init__` 116-130 [1]

### `class _InputBudgetExceeded` (133-134) [1]

### `class _ExportWriterError` (137-138) [1]

### `class _PromotionRollbackError` (141-147) [1]
- `__init__` 144-147 [1]

### `class _BundleDiscoveryResult` (150-158) [1]

### `class _StreamingExportWriters` (329-424) [1]
- `__init__` 332-339 [1]
- `open` 341-366 [1]
- `write_entry` 368-396 [1]
- `finalize_staged` 398-412 [1]
- `abort` 414-424 [1]
