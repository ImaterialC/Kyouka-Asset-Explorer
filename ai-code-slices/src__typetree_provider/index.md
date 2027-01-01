# `src/typetree_provider.py` — 1322L | 49.4 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:b33ccba40b8e
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `hashlib`, `importlib`, `json`, `os`, `stat`, `threading`, `collections`, `dataclasses`, `pathlib`, `typing`, `.config`; 6 deferred
- **Classes (4):**
  - `TypeTreeProviderError(ValueError)` L66-67 [1]
  - `JsonTypeTreeGenerator` L479-512 [2]
  - `DummyDllTypeTreeGeneratorAdapter` L515-564 [2]
  - `TypeTreeProvider` L614-804 [2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-478.py.txt`](01_L1-478.py.txt) | 1-478 | 17.2 | module: `clear_typetree_caches`..`_parse_json_typetree_payload` (10) |
| 2 | [`02_L479-893.py.txt`](02_L479-893.py.txt) | 479-893 | 16.2 | module: `__init__`..`_discover_provider_files` (11) |
| 3 | [`03_L894-1322.py.txt`](03_L894-1322.py.txt) | 894-1322 | 16.1 | module: `_compute_fingerprint`..`resolve_typetree_fingerprint` (4) |

## Symbols

### `module`
- `clear_typetree_caches` 51-55 [1]
- `_is_reparse_or_symlink` 70-78 [1]
- `_reject_link_components` 81-89 [1]
- `_normalize_assembly_key` 92-98 [1]
- `resolve_env_unity_version` 101-177 [1]
  - `_valid_ver` 109-113 [1]
  - `_walk_files` 132-155 [1]
- `_detect_unitypy_capabilities` 180-255 [1]
- `_hash_and_read_bounded_file` 258-311 [1]
- `_validate_and_normalize_nodes` 314-393 [1]
- `_extract_def_fields` 396-410 [1]
- `_parse_json_typetree_payload` 413-476 [1]
- `_cache_put` 567-577 [2]
- `_digests_match` 580-588 [2]
- `_stat_stamps_for_paths` 591-611 [2]
- `_discover_provider_files` 810-891 [2]
- `_compute_fingerprint` 894-914 [3]
- `preflight_typetree_path` 917-1014 [3]
- `load_typetree_provider` 1017-1286 [3]
- `resolve_typetree_fingerprint` 1289-1298 [3]

### `class TypeTreeProviderError` (66-67) [1]

### `class JsonTypeTreeGenerator` (479-512) [2]
- `__init__` 482-485 [2]
- `get_nodes_up` 487-512 [2]

### `class DummyDllTypeTreeGeneratorAdapter` (515-564) [2]
- `__init__` 518-529 [2]
- `get_nodes_up` 531-564 [2]

### `class TypeTreeProvider` (614-804) [2]
- `_create_generator_with_warnings` 633-740 [2]
- `create_generator` 742-745 [2]
- `attach_to_environment` 747-804 [2]
