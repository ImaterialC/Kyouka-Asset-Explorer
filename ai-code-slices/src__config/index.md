# `src/config.py` — 693L | 26.6 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:48b8beb5bb75
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `errno`, `importlib`, `json`, `os`, `re`, `shutil`, `sys`, `tempfile`, `threading`, `time`, `warnings`, `collections`, `contextlib`, `dataclasses`, `enum`, `pathlib`, `typing`, `.bundle_content_index`; 4 deferred
- **Classes (8):**
  - `ManifestType(Enum)` L350-353 [2]
  - `AssetType(Enum)` L356-359 [2]
  - `BundleType(Enum)` L362-365 [2]
  - `BundleSource(Enum)` L368-370 [2]
  - `PricoHost(Enum)` L373-375 [2]
  - `DownloadMode(str, Enum)` L378-383 [2]
  - `Config` L386-393 [2]
  - `RuntimeSettings` L396-693 [2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-349.py.txt`](01_L1-349.py.txt) | 1-349 | 12.5 | module: `process_file_lock`..`runtime_state_path` (16) |
| 2 | [`02_L350-693.py.txt`](02_L350-693.py.txt) | 350-693 | 14.1 | RuntimeSettings: `mode`..`for_legacy_api` (14) |

## Symbols

### `module`
- `process_file_lock` 32-76 [1]
- `_retry_sharing_violation` 82-90 [1]
- `read_text_with_retry` 93-94 [1]
- `replace_file_with_retry` 97-98 [1]
- `unlink_with_retry` 101-102 [1]
- `_parse_strict_int` 105-113 [1]
- `staged_path` 116-125 [1]
- `configure_unitypy` 128-145 [1]
- `legacy_master_candidates` 154-155 [1]
- `_portable_paths` 158-182 [1]
- `usmtoolkit_adx_test_exe_path` 200-202 [1]
- `get_master_db_path` 205-221 [1]
- `normalize_image_format` 233-247 [1]
- `available_cpu_count` 255-300 [1]
- `default_conversion_workers` 303-307 [1]
- `runtime_state_path` 310-347 [1]

### `class ManifestType` (350-353) [2]

### `class AssetType` (356-359) [2]

### `class BundleType` (362-365) [2]

### `class BundleSource` (368-370) [2]

### `class PricoHost` (373-375) [2]

### `class DownloadMode` (378-383) [2]

### `class Config` (386-393) [2]

### `class RuntimeSettings` (396-693) [2]
- prop `mode` 455-460 [2]
- prop `overwrite` 462-464 [2]
- prop `should_extract_unity` 466-470 [2]
- prop `should_convert_audio` 472-474 [2]
- prop `should_convert_video` 476-478 [2]
- `resolve_output_dir` 480-486 [2]
- `get_master_db_path` 488-490 [2]
- `resolve_vgmstream_path` 492-504 [2]
- `resolve_usmtoolkit_path` 506-518 [2]
- `resolve_usmtoolkit_adx_vgmstream_path` 520-530 [2]
- `save` 532-542 [2]
- `load` 544-548 [2]
- `_load_locked` 550-677 [2]
- `for_legacy_api` 679-693 [2]
