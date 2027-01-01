# `tests/test_cli_bundle_json.py` — 1119L | 48.7 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:9a18ea06173f
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `SyncBundlesJsonTests` [1-2]

## Context
- **Imports:** `__future__`, `contextlib`, `hashlib`, `io`, `json`, `os`, `re`, `subprocess`, `sys`, `tempfile`, `unittest`, `pathlib`, `requests`, `priconne_asset_extractor`, `src`; 1 deferred
- **Classes (3):**
  - `ListBundlesJsonTests(unittest.TestCase)` L121-442 [1]
  - `SyncBundlesJsonTests(unittest.TestCase)` L445-939 [1-2]
  - `CliValidationIsolationAndEntrypointTests(unittest.TestCase)` L942-1115 [2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-634.py.txt`](01_L1-634.py.txt) | 1-634 | 26.4 | module: `_manifest_map_fetch`..`test_quria_texture_sync_written_reused_skipped_existing_and_skip_any` (8) |
| 2 | [`02_L635-1119.py.txt`](02_L635-1119.py.txt) | 635-1119 | 22.3 | SyncBundlesJsonTests: `test_misora_story_and_lipsync_no_convert_json_and_bundle_list`..`test_zero_raw_japanese_characters_in_touched_files` (8) |

## Symbols

### `module`
- `_manifest_map_fetch` 97-111 [1]
  - `_fake_fetch` 100-109 [1]
- `_snapshot_tree` 114-118 [1]

### `class ListBundlesJsonTests` (121-442) [1]
- `test_explicit_version_overrides_pin_preserves_literal_and_warns_duplicates` 122-192 [1]
- `test_story_lipsync_sound_movie_and_empty_match_vs_no_manifest` 194-314 [1]
- `test_partial_parse_transport_http404_and_cancel_semantics` 316-390 [1]
- `test_strict_zero_disk_writes_including_live_probe_with_legacy_cwd_versions_json` 392-442 [1]

### `class SyncBundlesJsonTests` (445-939) [1-2]
- `_seed_manifests` 446-450 [1]
- `test_quria_texture_sync_written_reused_skipped_existing_and_skip_any` 452-633 [1]
  - `_fake_download` 470-483 [1]
  - `_fake_extract_matching` 485-497 [1]
- `test_misora_story_and_lipsync_no_convert_json_and_bundle_list` 635-723 [2]
  - `_fake_download` 666-672 [2]
- `test_policy_skipped_no_matching_images_and_failure_statuses` 725-825 [2]
  - `_fake_download` 752-758 [2]
- `test_integrity_error_partial_batch_manifest_error_and_redaction` 827-939 [2]
  - `_mixed_download` 845-855 [2]
  - `_fail_submanifest` 907-910 [2]

### `class CliValidationIsolationAndEntrypointTests` (942-1115) [2]
- `test_argparse_validation_matrix_exits_2` 943-969 [2]
- `test_bundle_list_validation_and_sanitizer` 971-991 [2]
- `test_missing_requests_entrypoint_json_fallbacks` 993-1016 [2]
- `test_subprocess_import_isolation_for_list_bundles_and_no_convert_sync` 1018-1085 [2]
- `test_zero_raw_japanese_characters_in_touched_files` 1087-1115 [2]

## Warnings
- Part 1 keeps a complete structural span at 634 lines (34 above the 600-line target; within the 10% semantic allowance). Byte and token limits remain enforced.
