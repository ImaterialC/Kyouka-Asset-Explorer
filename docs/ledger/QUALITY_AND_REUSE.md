# Quality Gates, Test Map, and Reuse Boundaries

## Validation contract

- Treat current source and tests as authoritative; a ledger description is a map, not proof.
- Run focused tests for the touched subsystem before broader validation.
- Run `py -3.12 -m tests.run_tier --tier 2 -v` for parser and CLI contracts, then `py -3.12 -m unittest discover -s tests -v` for full unittest discovery. Set `KYOUKA_STORY_SAMPLE_DIR=__nonexistent__` to keep optional external Story samples unavailable during hermetic verification.
- Run the workflow's compile and import checks on the exact candidate tree.
- Validate the exact candidate commit on the supported CI platforms before merge.
- Do not describe synthetic fixtures as proof of compatibility with real game files.
- Preserve failure, cancellation, bounded-resource, and cross-platform cases in regression coverage.

## CI workflow

The repository's quality workflow is defined in `.github/workflows/quality.yml`. It validates on Windows and Ubuntu using Python 3.12. Consult the workflow file for the exact current commands and dependency setup; do not duplicate a stale command list here.

## Test ownership map

| Subsystem | Primary tests |
| :--- | :--- |
| CDN version and manifest parsing | `tests/test_version_finder.py`, `tests/test_manifest_integrity.py`, `tests/test_exclude_filter.py` |
| Downloading and retry recovery | `tests/test_downloader.py`, `tests/test_download_reliability.py`, `tests/test_dataminer_planners.py`, `tests/test_download_handoff.py` |
| Delta and saved presets | `tests/test_delta_update.py`, `tests/test_preset_store.py`, `tests/test_config_migration.py` |
| Master DB update and metadata | `tests/test_db_updater.py`, `tests/test_cdb_master_adapter.py`, `tests/test_cdb_full_extract.py`, `tests/test_metadata_catalog.py`, `tests/test_db_browser.py` |
| Unity inspection and extraction | `tests/test_unity_text_export.py`, `tests/test_local_bundle_reuse.py`, `tests/test_atlas_utility.py`, `tests/test_bundle_renamer.py` |
| Local Unity inventory and evidence | `tests/test_asset_inventory.py`, `tests/test_metadata_catalog.py` |
| Story / CYSP / CDB parsing | `tests/test_story_deserializer.py`, `tests/test_cysp2skel.py`, `tests/test_coneshell_v3.py` |
| Public API, CLI, and marathon regressions | `tests/test_cli_exit_codes.py`, `tests/test_cli_update_master_db.py`, `tests/test_cli_bundle_json.py`, `tests/test_marathon_public_api_cli.py`, `tests/test_marathon_data_contracts.py`, `tests/test_marathon_regression.py` |
| Output path, SQLite URI, and process safety | `tests/test_path_safety.py`, `tests/test_runtime_state_paths.py`, `tests/test_sqlite_uri.py`, `tests/test_process_control.py`, `tests/test_worker_policy.py` |
| Translation and unit JSONL export | `tests/test_unit_jsonl_export.py`, `tests/test_cdb_full_extract.py`, `tests/test_unity_text_export.py` |
| Release publication and CI tier runner | `tests/test_release_publication.py`, `tests/run_tier.py` |

## Current unittest inventory

The following is the complete active `tests/test_*.py` inventory for the 1.1.7 candidate. `tests/run_tier.py` is the tier selector and is not itself a test module. Tier 2 also discovers unregistered test modules automatically.

```text
tests/test_asset_inventory.py
tests/test_atlas_utility.py
tests/test_bundle_renamer.py
tests/test_cdb_full_extract.py
tests/test_cdb_master_adapter.py
tests/test_cli_bundle_json.py
tests/test_cli_exit_codes.py
tests/test_cli_update_master_db.py
tests/test_coneshell_v3.py
tests/test_config_migration.py
tests/test_cysp2skel.py
tests/test_dataminer_planners.py
tests/test_db_browser.py
tests/test_db_updater.py
tests/test_delta_update.py
tests/test_download_handoff.py
tests/test_download_reliability.py
tests/test_downloader.py
tests/test_exclude_filter.py
tests/test_local_bundle_reuse.py
tests/test_manifest_integrity.py
tests/test_marathon_data_contracts.py
tests/test_marathon_public_api_cli.py
tests/test_marathon_regression.py
tests/test_metadata_catalog.py
tests/test_path_safety.py
tests/test_preset_store.py
tests/test_process_control.py
tests/test_release_publication.py
tests/test_runtime_state_paths.py
tests/test_sqlite_uri.py
tests/test_story_deserializer.py
tests/test_unit_jsonl_export.py
tests/test_unity_text_export.py
tests/test_version_finder.py
tests/test_worker_policy.py
```

This inventory and the ownership map above are synchronized to the active source tree. Confirm exact filenames there before running a targeted command.

## Reuse and extraction boundaries

The code is organized around separable capabilities: manifest/download abstractions, schema-aware Master DB access, Unity object inspection, the local inventory, evidence correlation, and translation export. Reuse a subsystem only after tracing its source dependencies, data contracts, output-path assumptions, and tests. Do not copy a GUI-bound helper into a standalone tool without identifying and replacing its dependencies.

## Licensing

The repository source is MIT-licensed. Preserve the MIT notice when reusing substantial portions of repository code. Game files, third-party artwork, proprietary tools, and external converters have separate ownership/licensing terms.
