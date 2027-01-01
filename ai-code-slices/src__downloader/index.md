# `src/downloader.py` — 717L | 29.1 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:f023da4fdbb8
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `RobustDownloader` [1-2]

## Context
- **Imports:** `__future__`, `dataclasses`, `hashlib`, `os`, `re`, `tempfile`, `threading`, `time`, `weakref`, `pathlib`, `typing`, `requests`, `.config`
- **Classes (8):**
  - `InFlightTransfer` L22-31 [1]
  - `TransferSnapshot` L34-39 [1]
  - `TransferTelemetryMailbox` L42-137 [1]
  - `DownloadCancelledError(RuntimeError)` L140-141 [1]
  - `DownloadSizeLimitExceeded(OSError)` L144-145 [1]
  - `DownloadIntegrityError(OSError)` L148-149 [1]
  - `IncompleteTransferError(DownloadIntegrityError)` L152-153 [1]
  - `RobustDownloader` L156-716 [1-2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-327.py.txt`](01_L1-327.py.txt) | 1-327 | 11.0 | module: `__init__`..`should_skip` (20) |
| 2 | [`02_L328-717.py.txt`](02_L328-717.py.txt) | 328-717 | 18.1 | RobustDownloader: `get`..`fetch_text` (3) |

## Symbols

### `class InFlightTransfer` (22-31) [1]

### `class TransferSnapshot` (34-39) [1]

### `class TransferTelemetryMailbox` (42-137) [1]
- `__init__` 48-59 [1]
- `begin_http` 61-63 [1]
- `end_http` 65-67 [1]
- `allocate_token` 69-73 [1]
- `start_transfer` 75-92 [1]
- `update_transfer` 94-112 [1]
- `reset_transfer` 114-126 [1]
- `finish_transfer` 128-130 [1]
- `snapshot` 132-137 [1]

### `class DownloadCancelledError` (140-141) [1]

### `class DownloadSizeLimitExceeded` (144-145) [1]

### `class DownloadIntegrityError` (148-149) [1]

### `class IncompleteTransferError` (152-153) [1]

### `class RobustDownloader` (156-716) [1-2]
- `__init__` 172-192 [1]
- `_get_session` 194-206 [1]
- `_build_session` 208-222 [1]
- `cancel` 224-225 [1]
- prop `is_cancelled` 227-229 [1]
- `close` 231-240 [1]
- `_normalize_expected_md5` 242-249 [1]
- `_file_md5` 251-257 [1]
- `_create_part_path` 259-277 [1]
- `_is_retryable_error` 279-291 [1]
- `should_skip` 293-326 [1]
- `get` 328-421 [2]
  - `_release_http` 369-377 [2]
  - `_tracked_close` 397-407 [2]
  - `_tracked_close` 411-418 [2]
- `download` 423-626 [2]
- `fetch_text` 628-716 [2]
