# `src/delta_update.py` — 1382L | 55.2 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:0f7e9fe72dd4
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `hashlib`, `json`, `os`, `re`, `sqlite3`, `tempfile`, `threading`, `contextlib`, `dataclasses`, `pathlib`, `typing`, `.config`, `.download_handoff`, `.files`, `.metadata_asset_links`, `.metadata_catalog`, `.path_safety`, `.translation_export`; 4 deferred
- **Classes (4):**
  - `ManifestTarget` L107-178 [1]
  - `ManifestDiff` L181-185 [1]
  - `ChangedMasterRecord` L188-193 [1]
  - `DeltaPlan` L196-235 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-482.py.txt`](01_L1-482.py.txt) | 1-482 | 17.8 | module: `_state_transaction_lock`..`build_master_record_snapshot` (16) |
| 2 | [`02_L483-907.py.txt`](02_L483-907.py.txt) | 483-907 | 16.8 | module: `diff_master_record_snapshots`..`_snapshot_stamp` (10) |
| 3 | [`03_L908-1382.py.txt`](03_L908-1382.py.txt) | 908-1382 | 20.6 | module: `prepare_delta_plan`..`discover_cached_manifest_versions` (4) |

## Symbols

### `module`
- `_state_transaction_lock` 30-39 [1]
- `_safe_int` 92-96 [1]
- `_safe_string_tuple` 99-104 [1]
- `_relative_path` 238-245 [1]
- `build_manifest_targets` 248-289 [1]
- `_target_state_key` 292-293 [1]
- `diff_manifest_targets` 296-318 [1]
- `_readonly_connection` 321-322 [1]
- `_is_invalid_derived_master_db` 325-383 [1]
- `build_master_record_snapshot` 386-480 [1]
- `diff_master_record_snapshots` 483-507 [2]
- `export_changed_master_translation_entries` 510-650 [2]
- `_merge_translation_export` 653-712 [2]
- `_master_index_records` 715-741 [2]
- `_scope_ids` 744-768 [2]
- `classify_manifest_targets` 771-815 [2]
- `_state_path` 818-819 [2]
- `_load_state` 822-871 [2]
- `_save_state` 874-889 [2]
- `_snapshot_stamp` 892-905 [2]
  - `stamp` 895-900 [2]
- `prepare_delta_plan` 908-1275 [3]
  - `unavailable` 927-931 [3]
- `resolve_master_translation_records` 1278-1315 [3]
- `resolve_delta_targets` 1318-1349 [3]
- `discover_cached_manifest_versions` 1352-1364 [3]

### `class ManifestTarget` (107-178) [1]
- prop `is_cdb_or_sig` 122-127 [1]
- prop `identity` 129-135 [1]
- `to_dict` 137-149 [1]
- `from_dict` 151-164 [1]
- `to_metadata_match` 166-178 [1]

### `class ManifestDiff` (181-185) [1]

### `class ChangedMasterRecord` (188-193) [1]

### `class DeltaPlan` (196-235) [1]
- `select` 216-235 [1]
