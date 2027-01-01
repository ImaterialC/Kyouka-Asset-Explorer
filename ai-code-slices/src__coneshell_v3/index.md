# `src/coneshell_v3.py` — 1294L | 58.0 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:d1fe604d05de
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `argparse`, `errno`, `hashlib`, `json`, `os`, `re`, `shutil`, `sqlite3`, `stat`, `struct`, `sys`, `tempfile`, `dataclasses`, `pathlib`, `typing`, `.path_safety`, `path_safety`; 4 deferred
- **Classes (4):**
  - `ReadLimits` L88-112 [1]
  - `CdbError(Exception)` L115-119 [1]
  - `V3Header` L122-138 [1]
  - `_ArgumentParser(argparse.ArgumentParser)` L1235-1238 [3]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-418.py.txt`](01_L1-418.py.txt) | 1-418 | 15.7 | module: `_load_cryptography_crypto`..`lz4_block_decode_bounded` (12) |
| 2 | [`02_L419-869.py.txt`](02_L419-869.py.txt) | 419-869 | 20.9 | module: `decode_v3_payload`..`_atomic_promote` (16) |
| 3 | [`03_L870-1294.py.txt`](03_L870-1294.py.txt) | 870-1294 | 21.4 | module: `_write_json_atomic`..`main` (6) |

## Symbols

### `module`
- `_load_cryptography_crypto` 60-83 [1]
- `_rotr32` 141-146 [1]
- `_pcg_loop` 149-162 [1]
- `derive_v3_aes_key` 165-197 [1]
- `parse_v3_header` 200-248 [1]
- `_read_certificate_material` 251-267 [1]
- `derive_v3_public_key_pem` 270-293 [1]
- `verify_v3_rsa_signature` 296-332 [1]
- `decrypt_v3_aes_gcm` 335-349 [1]
- `lz4_block_decode_bounded` 352-416 [1]
  - `read_extended_length` 362-376 [1]
- `decode_v3_payload` 419-474 [2]
- `_is_reparse_or_symlink` 477-486 [2]
- `_reject_link_components` 489-495 [2]
- `_canonical` 498-500 [2]
- `_paths_alias` 503-509 [2]
- `_validate_input_file` 512-553 [2]
- `_validate_output_target` 556-575 [2]
- `_ensure_distinct_paths` 578-583 [2]
- `_sqlite_uri` 586-587 [2]
- `_same_file_snapshot` 590-597 [2]
- `validate_obfuscated_sqlite` 600-715 [2]
  - `_bounded_progress` 634-637 [2]
- `_hash_expected` 718-724 [2]
- `_hash_staged_file` 727-761 [2]
- `_atomic_temp_file` 764-777 [2]
- `_copy_exclusive` 780-812 [2]
- `_atomic_promote` 815-867 [2]
- `_write_json_atomic` 870-877 [3]
- `_fail` 880-886 [3]
- `inspect_cdb_v3` 889-1232 [3]
  - `_check_existing_sqlite_match` 1126-1149 [3]
- `build_argument_parser` 1241-1260 [3]
- `main` 1263-1290 [3]

### `class ReadLimits` (88-112) [1]
- `__post_init__` 99-112 [1]

### `class CdbError` (115-119) [1]
- `__init__` 116-119 [1]

### `class V3Header` (122-138) [1]

### `class _ArgumentParser` (1235-1238) [3]
- `error` 1236-1238 [3]
