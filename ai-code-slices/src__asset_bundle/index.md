# `src/asset_bundle.py` — 897L | 39.6 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:d63f6294c308
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `AssetBundle` [1-2]

## Context
- **Imports:** `__future__`, `threading`, `contextlib`, `pathlib`, `typing`, `.abc`, `.asset_inventory`, `.bundle_content_index`, `.coneshell_v3`, `.config`, `.derivative_layout`, `.files`, `.monobehaviour_extractors`, `.path_safety`, `.process_control`, `.story_deserializer`, `.typetree_provider`, `.unity_text`; 1 deferred
- **Classes (2):**
  - `BundleInspectionLimitError(RuntimeError)` L91-92 [1]
  - `AssetBundle(AbstractManifestFile, FileContainer[BundleFile])` L124-897 [1-2]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-277.py.txt`](01_L1-277.py.txt) | 1-277 | 9.8 | module: `_sniff_forbidden_magic`..`_read` (16) |
| 2 | [`02_L278-897.py.txt`](02_L278-897.py.txt) | 278-897 | 29.8 | AssetBundle: `inspect_bundle_details`..`extract_matching` (3) |

## Symbols

### `module`
- `_sniff_forbidden_magic` 51-70 [1]
- `_validate_unity_bundle_input` 73-83 [1]
- `_object_declared_byte_size` 86-88 [1]
- `_get_unitypy` 100-121 [1]

### `class BundleInspectionLimitError` (91-92) [1]

### `class AssetBundle` (124-897) [1-2]
- `__init__` 125-143 [1]
- `from_local` 145-153 [1]
- prop `base_dir` 155-157 [1]
- prop `raw_path` 159-161 [1]
- prop `original_name` 163-168 [1]
- prop `name` 170-173 [1]
- prop `path` 175-190 [1]
- prop `url` 192-195 [1]
- prop `files` 197-201 [1]
- `release` 203-205 [1]
- `_collect_bundle_files_from_env` 207-248 [1]
- `_read` 250-276 [1]
- `inspect_bundle_details` 278-724 [2]
- `inspect_content` 726-729 [2]
- `extract_matching` 731-897 [2]

## Warnings
- Part 2 keeps a complete structural span at 620 lines (20 above the 600-line target; within the 10% semantic allowance). Byte and token limits remain enforced.
