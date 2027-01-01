# `tests/test_unity_text_export.py` — 1509L | 69.4 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:589aed603eea
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `UnityTextExporterAndParserLabTests` [2-3]

## Context
- **Imports:** `__future__`, `base64`, `csv`, `json`, `os`, `sqlite3`, `struct`, `tempfile`, `unittest`, `pathlib`, `types`, `src`
- **Classes (5):**
  - `StoryDeserializerStreamingTests(unittest.TestCase)` L168-290 [1]
  - `UnityTextBoundsAndTypeTreeTests(unittest.TestCase)` L293-440 [1]
  - `InventoryV7AndIndexV5Tests(unittest.TestCase)` L443-604 [2]
  - `PayloadSnifferAndMonoBehaviourTests(unittest.TestCase)` L607-730 [2]
  - `UnityTextExporterAndParserLabTests(unittest.TestCase)` L733-1505 [2-3]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-442.py.txt`](01_L1-442.py.txt) | 1-442 | 18.1 | module: `_encode_story_arg`..`test_has_game_specific_typetree_rejects_generic_header_and_empty_assembly` (12) |
| 2 | [`02_L443-966.py.txt`](02_L443-966.py.txt) | 443-966 | 24.5 | module: `test_legacy_v1_pre_object_index_migrates_to_v7`..`test_story_deserializer_mid_command_max_fields_unknown_cap_and_arg_size_skip` (9) |
| 3 | [`03_L967-1509.py.txt`](03_L967-1509.py.txt) | 967-1509 | 26.8 | UnityTextExporterAndParserLabTests: `test_unity_text_surrogate_rejection_bom_json_and_generic_typetree_levels`..`test_unity_text_export_100pct_load_failure_writer_abort_and_rollback_errors` (5) |

## Symbols

### `module`
- `_encode_story_arg` 82-84 [1]
- `_pack_story_command` 87-93 [1]
- `_build_story_payload` 96-100 [1]
- `_make_fake_object` 103-153 [1]
  - cls `_FakeObj` 133-151 [1]
    - `__init__` 134-140 [1]
    - `read` 142-143 [1]
    - `read_typetree` 145-148 [1]
    - `peek_name` 150-151 [1]
- `_make_script_ref` 156-165 [1]

### `class StoryDeserializerStreamingTests` (168-290) [1]
- `test_legacy_golden_master_freeze` 169-196 [1]
- `test_streaming_lossless_emits_all_opcodes_without_clean_text` 198-228 [1]
- `test_streaming_bounds_exact_vs_overflow_and_anomalies` 230-290 [1]

### `class UnityTextBoundsAndTypeTreeTests` (293-440) [1]
- `test_non_unity_manifest_routes_and_load_guards` 294-323 [1]
- `test_deep_json_is_partial_and_extensionless_bundle_keeps_sibling` 325-346 [1]
- `test_exact_vs_overflow_bounds_and_full_path_identity` 348-395 [1]
- `test_has_game_specific_typetree_rejects_generic_header_and_empty_assembly` 397-440 [1]

### `class InventoryV7AndIndexV5Tests` (443-604) [2]
- `test_legacy_v1_pre_object_index_migrates_to_v7` 444-494 [2]
- `test_preview_vs_corpus_stamping_and_partial_never_current` 496-578 [2]
- `test_bundle_content_index_v5_partial_never_excludes` 580-604 [2]

### `class PayloadSnifferAndMonoBehaviourTests` (607-730) [2]
- `test_payload_sniffer_matrix_and_precedence` 608-649 [2]
- `test_consttext_and_subtitle_honest_extraction` 651-730 [2]

### `class UnityTextExporterAndParserLabTests` (733-1505) [2-3]
- `test_g07_never_calls_unitypy_on_forbidden_files_or_magic` 734-763 [2]
- `test_end_to_end_export_formula_hardening_zero_jp_coverage_and_rollback` 765-909 [2]
  - `_failing_promote` 882-886 [2]
- `test_cli_export_unity_text_argument_parsing` 911-930 [2]
- `test_story_deserializer_mid_command_max_fields_unknown_cap_and_arg_size_skip` 932-965 [2]
- `test_unity_text_surrogate_rejection_bom_json_and_generic_typetree_levels` 967-992 [3]
- `test_bundle_content_index_story_sniffer_utf8_and_v5_fail_closed` 994-1052 [3]
- `test_asset_bundle_and_inventory_unparsed_typetree_atomic_migration_and_v7_cols` 1054-1230 [3]
  - cls `_FailingConn` 1195-1210 [3]
    - `__init__` 1196-1197 [3]
    - `__enter__` 1198-1200 [3]
    - `__exit__` 1201-1202 [3]
    - `execute` 1203-1206 [3]
    - `executemany` 1207-1208 [3]
    - `close` 1209-1210 [3]
- `test_unity_text_export_limits_max_files_hardlinks_magic_spine_and_budget` 1232-1405 [3]
- `test_unity_text_export_100pct_load_failure_writer_abort_and_rollback_errors` 1407-1505 [3]
  - `_flaky_replace` 1467-1472 [3]
  - `_fail_second_promote` 1477-1481 [3]
