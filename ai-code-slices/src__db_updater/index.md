# `src/db_updater.py` — 2196L | 88.8 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:c20401e9747e
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `DatabaseUpdater` [2-5]

## Context
- **Imports:** `__future__`, `errno`, `hashlib`, `ipaddress`, `json`, `math`, `os`, `re`, `shutil`, `socket`, `sqlite3`, `stat`, `tempfile`, `threading`, `time`, `contextlib`, `dataclasses`, `http`, `pathlib`, `typing`, `urllib`, `.config`, `.metadata_catalog`, `.path_safety`; 11 deferred
- **Classes (9):**
  - `_PinnedHTTPSHandler(HTTPSHandler)` L173-193 [1]
  - `_HTTPSOnlyRedirectHandler(HTTPRedirectHandler)` L196-208 [1]
  - `DatabaseUpdateError(RuntimeError)` L286-287 [1]
  - `DatabaseUpdateCancelledError(DatabaseUpdateError)` L290-291 [1]
  - `_PathLockEntry` L299-303 [1]
  - `MasterDbUpdateResult` L346-385 [1]
  - `RemoteDatabaseInfo` L579-590 [2]
  - (+2 more)

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-439.py.txt`](01_L1-439.py.txt) | 1-439 | 15.5 | module: `_validate_https_endpoint`..`_is_reparse_or_symlink` (16) |
| 2 | [`02_L440-882.py.txt`](02_L440-882.py.txt) | 440-882 | 16.4 | module: `_open_lock_file_nofollow`..`_cdb_cache_dir` (18) |
| 3 | [`03_L883-1333.py.txt`](03_L883-1333.py.txt) | 883-1333 | 18.4 | DatabaseUpdater: `_resolve_official_cdb_target`..`_snapshot_local_db_state` (13) |
| 4 | [`04_L1334-1768.py.txt`](04_L1334-1768.py.txt) | 1334-1768 | 19.9 | DatabaseUpdater: `ensure_latest_detailed`..`_download_and_install_official_cdb_locked` (5) |
| 5 | [`05_L1769-2196.py.txt`](05_L1769-2196.py.txt) | 1769-2196 | 18.7 | DatabaseUpdater: `_download_and_install_official_cdb_with_outcome_locked`..`_download_and_install_locked` (5) |

## Symbols

### `module`
- `_validate_https_endpoint` 56-73 [1]
- `_resolve_public_addresses` 76-141 [1]
- `_pinned_https_connection_class` 144-170 [1]
  - cls `PinnedHTTPSConnection` 148-168 [1]
    - `__init__` 149-153 [1]
    - `_connect_to_validated_ip` 155-168 [1]
- `_open_https_url` 211-233 [1]
- `master_db_source_details` 236-250 [1]
- `bundled_database_candidates` 267-278 [1]
- `_raise_if_cancelled` 294-296 [1]
- `_reset_child_locks` 310-314 [1]
- `_validate_lock_timeout` 324-332 [1]
- `_dedupe_warnings` 335-343 [1]
- `_lock_poll_interval` 388-397 [1]
- `_locked_path_entry` 400-431 [1]
  - `poll` 409-410 [1]
- `_is_reparse_or_symlink` 434-437 [1]
- `_open_lock_file_nofollow` 440-471 [2]
- `_master_db_inprocess_lock` 474-483 [2]
- `_master_db_update_lock` 486-534 [2]
- `_write_atomic_backup` 537-552 [2]
- `_create_unique_staging_path` 555-567 [2]
- `_enforce_master_db_download_limit` 570-576 [2]
- `_header` 600-605 [2]
- `parse_remote_database_info` 608-647 [2]

### `class _PinnedHTTPSHandler` (173-193) [1]
- `https_open` 176-193 [1]

### `class _HTTPSOnlyRedirectHandler` (196-208) [1]
- `redirect_request` 199-208 [1]

### `class DatabaseUpdateError` (286-287) [1]

### `class DatabaseUpdateCancelledError` (290-291) [1]

### `class _PathLockEntry` (299-303) [1]

### `class MasterDbUpdateResult` (346-385) [1]
- `to_json_dict` 366-385 [1]

### `class RemoteDatabaseInfo` (579-590) [2]

### `class DatabaseValidation` (593-597) [2]

### `class DatabaseUpdater` (650-2196) [2-5]
- `__init__` 653-689 [2]
- `set_telemetry` 691-693 [2]
- `_tracked_https_open` 695-706 [2]
- `for_settings` 708-734 [2]
- `_log` 736-745 [2]
- `validate_database_file` 747-819 [2]
- `get_local_metadata` 821-828 [2]
- `_record_adopted_database` 830-870 [2]
- `_downloader_settings` 872-878 [2]
- `_cdb_cache_dir` 880-881 [2]
- `_resolve_official_cdb_target` 883-954 [3]
- `_file_md5` 956-962 [3]
- `_file_sha256` 964-970 [3]
- `_is_valid_hex` 972-974 [3]
- `_read_official_cdb_provenance` 976-986 [3]
- `_is_local_official_cdb_contract_current` 988-1028 [3]
- `_local_cdb_candidates` 1030-1041 [3]
- `_find_verified_local_cdb_for_offline_rebuild` 1043-1100 [3]
- `_find_verified_local_cdb` 1102-1138 [3]
- `inspect_remote` 1140-1177 [3]
- `check_for_update` 1179-1185 [3]
- `_needs_update` 1187-1244 [3]
- `_snapshot_local_db_state` 1246-1332 [3]
- `ensure_latest_detailed` 1334-1380 [4]
  - `check_or_update` 1356-1363 [4]
- `ensure_latest` 1382-1397 [4]
- `_ensure_latest_locked` 1399-1414 [4]
- `_ensure_latest_detailed_locked` 1416-1751 [4]
- `_download_and_install_official_cdb_locked` 1753-1767 [4]
- `_download_and_install_official_cdb_with_outcome_locked` 1769-1843 [5]
- `_install_official_cdb_from_local_locked` 1845-1863 [5]
- `_install_official_cdb_from_local_with_outcome_locked` 1865-2024 [5]
  - `_rollback_official_cdb_state` 1933-1956 [5]
- `download_and_install` 2026-2045 [5]
- `_download_and_install_locked` 2047-2196 [5]
