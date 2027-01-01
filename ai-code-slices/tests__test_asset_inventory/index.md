# `tests/test_asset_inventory.py` — 1463L | 67.4 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:e43b55fdd326
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `AssetInventoryTests` [1-3]

## Context
- **Imports:** `__future__`, `hashlib`, `sqlite3`, `tempfile`, `unittest`, `contextlib`, `pathlib`, `src`
- **Classes (2):**
  - `AssetInventoryTests(unittest.TestCase)` L36-1393 [1-3]
  - `BundleLocalPathUpdateTests(unittest.TestCase)` L1396-1459 [3]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-475.py.txt`](01_L1-475.py.txt) | 1-475 | 22.4 | module: `_sqlite_connection`..`test_v1_inventory_migrates_without_losing_existing_bundle_objects` (10) |
| 2 | [`02_L476-965.py.txt`](02_L476-965.py.txt) | 476-965 | 22.9 | AssetInventoryTests: `test_v3_inventory_migration_preserves_existing_japanese_text_rows`..`test_same_bundle_basename_in_different_paths_remains_distinct` (6) |
| 3 | [`03_L966-1463.py.txt`](03_L966-1463.py.txt) | 966-1463 | 22.0 | AssetInventoryTests: `test_search_treats_sql_wildcards_as_literal_characters`..`test_locked_db_warns_without_rolling_back_completed_rename` (12) |

## Symbols

### `module`
- `_sqlite_connection` 24-33 [1]

### `class AssetInventoryTests` (36-1393) [1-3]
- `test_indexes_and_searches_object_metadata_with_cdn_identity` 37-100 [1]
- `test_stores_pool_token_manifest_md5_and_actual_local_hashes_separately` 102-159 [1]
- `test_same_size_local_bundle_mutation_invalidates_inventory_and_text_scan` 161-184 [1]
- `test_inventory_local_digest_mismatch_invalidates_even_with_manifest_md5` 186-203 [1]
- `test_manifest_digest_requires_local_file_bytes` 205-222 [1]
- `test_manifest_md5_mismatch_does_not_replace_existing_inventory_rows` 224-266 [1]
- `test_duplicate_cab_path_ids_have_distinct_entries` 268-282 [1]
- `test_indexes_and_exports_japanese_fields_with_exact_unity_provenance` 284-351 [1]
- `test_v1_inventory_migrates_without_losing_existing_bundle_objects` 353-474 [1]
- `test_v3_inventory_migration_preserves_existing_japanese_text_rows` 476-556 [2]
- `test_v3_migration_streams_object_and_text_rows_in_bounded_batches` 558-743 [2]
  - `observe_batches` 668-671 [2]
- `test_v3_migration_rolls_back_temporary_schema_on_copy_failure` 745-848 [2]
- `test_duplicate_path_ids_and_object_types_are_indexed_as_distinct_objects` 850-900 [2]
- `test_reindexing_replaces_stale_object_rows_atomically` 902-934 [2]
- `test_same_bundle_basename_in_different_paths_remains_distinct` 936-964 [2]
- `test_search_treats_sql_wildcards_as_literal_characters` 966-991 [3]
- `test_exact_japanese_text_lookup_uses_equality_and_truth_version` 993-1056 [3]
- `test_typed_identifier_tokens_match_object_names_and_containers_only` 1058-1166 [3]
- `test_v5_inventory_migration_adds_story_parser_columns_and_preserves_existing_rows` 1168-1279 [3]
- `test_story_id_identifier_matches_are_scoped_to_story_manifest_and_include_parsed_fields` 1281-1380 [3]
- `test_rejects_a_database_created_with_a_newer_schema` 1382-1393 [3]

### `class BundleLocalPathUpdateTests` (1396-1459) [3]
- `setUp` 1397-1403 [3]
- `seed` 1405-1417 [3]
- `snapshot` 1419-1424 [3]
- `test_missing_inventory_is_not_created` 1426-1428 [3]
- `test_exact_binding_and_apply_revert_preserve_metadata` 1430-1447 [3]
- `test_locked_db_warns_without_rolling_back_completed_rename` 1449-1459 [3]
