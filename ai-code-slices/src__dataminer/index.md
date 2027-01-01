# `src/dataminer.py` — 4641L | 197.5 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:72ad9643b080
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `Dataminer` [2-10], `Dataminer._run_pipeline` [7-10]

## Context
- **Imports:** `__future__`, `gc`, `inspect`, `threading`, `collections`, `concurrent`, `contextlib`, `dataclasses`, `datetime`, `pathlib`, `typing`, `.`, `.abc`, `.asset_bundle`, `.asset_inventory`, `.bundle_content_index`, `.cli_json_reports`, `.config`, `.cysp2skel`, `.dataminer_workers`, `.db_updater`, `.download_handoff`, `.downloader`, `.failed_task_store`, `.files`, `.local_bundle_reuse`, `.local_convert_planner`, `.manifests`, `.mdb`, `.metadata_asset_links`, `.metadata_catalog` (+6 more); 1 deferred
- **Classes (5):**
  - `DataminePreview` L178-214 [1]
  - `DatamineSummary` L217-242 [1]
  - `_ResolvedTarget` L245-249 [1]
  - `DatamineCallbacks` L275-283 [1]
  - `Dataminer` L490-4641 [2-10]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-453.py.txt`](01_L1-453.py.txt) | 1-453 | 14.5 | module: `_metadata_manifest_kind`..`_emit_stage` (15) |
| 2 | [`02_L454-915.py.txt`](02_L454-915.py.txt) | 454-915 | 17.6 | module: `_emit_progress`..`find_cdn_asset_queries` (17) |
| 3 | [`03_L916-1460.py.txt`](03_L916-1460.py.txt) | 916-1460 | 24.3 | Dataminer: `cross_reference_metadata_with_indexed_unity_text`..`download_cdn_assets` (3) |
| 4 | [`04_L1461-1801.py.txt`](04_L1461-1801.py.txt) | 1461-1801 | 14.7 | Dataminer: `cysp2skel`..`list_bundles_readonly` (5) |
| 5 | [`05_L1802-2252.py.txt`](05_L1802-2252.py.txt) | 1802-2252 | 24.0 | Dataminer: `preview_targets`..`datamine` (2) |
| 6 | [`06_L2253-2740.py.txt`](06_L2253-2740.py.txt) | 2253-2740 | 20.5 | Dataminer: `retry_failed`..`convert_local_files` (2) |
| 7 | [`07_L2741-3227.py.txt`](07_L2741-3227.py.txt) | 2741-3227 | 21.5 | Dataminer: `download_spine_dependencies`..`_run_pipeline` (3) |
| 8 | [`08_L3228-3723.py.txt`](08_L3228-3723.py.txt) | 3228-3723 | 21.4 | cont: `_run_pipeline` |
| 9 | [`09_L3724-4145.py.txt`](09_L3724-4145.py.txt) | 3724-4145 | 17.6 | cont: `_run_pipeline` |
| 10 | [`10_L4146-4641.py.txt`](10_L4146-4641.py.txt) | 4146-4641 | 21.3 | def Dataminer._run_pipeline: `_handle_download_result`..`get_skel` (5) |

## Symbols

### `module`
- `_metadata_manifest_kind` 166-175 [1]
- `_manifest_raw_path` 252-256 [1]
- `_target_identity_key` 259-272 [1]
- `_preview_request_key` 286-311 [1]
- `_manifest_item_kind` 314-321 [1]
- `_download_integrity_outcome` 324-386 [1]
- `_bundle_identity` 389-391 [1]
- `_inventory_needs_reindex` 394-396 [1]
- `_iter_worker_results` 400-414 [1]
- `_bundle_inspection_worker_count` 420-429 [1]
- `_conversion_worker_count` 432-437 [1]
- `_emit_log` 440-446 [1]
- `_emit_stage` 449-451 [1]
- `_emit_progress` 454-463 [2]
- `_emit_telemetry` 466-472 [2]
- `_download_accepts_target_id` 475-487 [2]

### `class DataminePreview` (178-214) [1]
- prop `total_files` 203-205 [1]
- prop `total_bytes` 207-214 [1]

### `class DatamineSummary` (217-242) [1]

### `class _ResolvedTarget` (245-249) [1]

### `class DatamineCallbacks` (275-283) [1]

### `class Dataminer` (490-4641) [2-10]
- `__init__` 505-533 [2]
- prop `version` 535-537 [2]
- prop `settings` 539-549 [2]
- `reset_database_cache` 551-560 [2]
- `download_mdb` 562-582 [2]
- `disable_multiprocessing` 584-586 [2]
- `enable_multiprocessing` 588-590 [2]
- `get_master_db_path` 592-594 [2]
- prop `mdb` 596-626 [2]
- `get_metadata_catalog` 628-630 [2]
- `get_asset_inventory` 632-638 [2]
- `find_cdn_assets` 639-673 [2]
- `find_cdn_asset_queries` 677-914 [2]
- `cross_reference_metadata_with_indexed_unity_text` 916-1093 [3]
- `find_indexed_unity_objects` 1095-1155 [3]
- `download_cdn_assets` 1157-1459 [3]
  - `_emit_unmatched_failed` 1221-1242 [3]
- prop `cysp2skel` 1461-1469 [4]
- `refresh_manifests` 1471-1475 [4]
- `get_manifests` 1477-1500 [4]
- `list_available_manifests` 1502-1528 [4]
- `list_bundles_readonly` 1530-1800 [4]
- `preview_targets` 1802-2165 [5]
- `datamine` 2167-2251 [5]
- `retry_failed` 2253-2569 [6]
  - `merge_summary` 2269-2299 [6]
- `convert_local_files` 2571-2739 [6]
- `download_spine_dependencies` 2741-2781 [7]
- `_index_asset_inventory_only` 2783-3002 [7]
- `_run_pipeline` 3004-4514 [7-10]
  - `unique_destination` 3034-3048 [7]
  - `_finalize_sync_recorder` 3124-3156 [7]
  - `_record_target` 3236-3248 [8]
  - `_flush_failed_records` 3274-3287 [8]
  - `_download_item` 3289-3343 [8]
  - `_record_conversion_failure` 3345-3400 [8]
  - `_enqueue_conversion` 3402-3434 [8]
  - `_apply_profile_and_route` 3436-3520 [8]
  - `_emit_inspect_progress` 3522-3533 [8]
  - `_route_bundle_stage2` 3535-3684 [8]
  - `_handle_broken_inspect_pool` 3686-3722 [8]
  - `_handle_broken_convert_pool` 3724-3756 [9]
  - `_process_inspection_result` 3758-3899 [9]
  - `_process_conversion_result` 3901-4062 [9]
  - `_initiate_cancel` 4064-4083 [9]
  - `warn` 4482-4483 [10]
  - `locked_failures` 4488-4491 [10]
- `_handle_download_result` 4516-4585 [10]
- `_save_failed_records` 4587-4604 [10]
- `load_failed_records` 4606-4611 [10]
- `clear_failed_records` 4613-4615 [10]
- `get_skel` 4617-4641 [10]
