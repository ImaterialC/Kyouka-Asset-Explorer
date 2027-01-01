# `src/cdb_master_adapter.py` — 1110L | 43.4 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:567efc6369a2
> Cite original lines (`orig_line = slice_start + local_line - 1`).

## Context
- **Imports:** `__future__`, `hashlib`, `json`, `os`, `re`, `sqlite3`, `stat`, `tempfile`, `collections`, `contextlib`, `dataclasses`, `datetime`, `pathlib`, `typing`, `.`, `.cdb_anchor_map`, `.coneshell_v3`, `.path_safety`; 3 deferred
- **Classes (3):**
  - `CdbMasterAdapterError(RuntimeError)` L84-90 [1]
  - `DerivedMasterDbResult` L93-122 [1]
  - `_ProjectionMismatch(CdbMasterAdapterError)` L501-502 [1]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-504.py.txt`](01_L1-504.py.txt) | 1-504 | 18.3 | module: `__init__`..`_apply_adapter_policy` (18) |
| 2 | [`02_L505-1110.py.txt`](02_L505-1110.py.txt) | 505-1110 | 25.1 | module: `_copy_projection`..`_build_derived_master_db_locked` (5) |

## Symbols

### `module`
- `_quote_ident` 125-126 [1]
- `_normalize_sqlite_type_affinity` 129-157 [1]
- `_is_valid_hex_digest` 160-161 [1]
- `compute_adapter_contract_sha256` 164-224 [1]
- `current_master_adapter_contract_sha256` 227-229 [1]
- `is_matching_adapter_contract` 232-251 [1]
- `_sha256_file` 254-259 [1]
- `_md5_file` 262-267 [1]
- `_detect_input_kind` 270-302 [1]
- `_create_unique_temp` 305-317 [1]
- `_open_readonly_source` 320-344 [1]
  - `_progress` 333-335 [1]
- `_read_existing_provenance` 347-354 [1]
- `_validate_derived_database` 357-379 [1]
- `_can_reuse_existing` 382-447 [1]
- `_skip_projection` 460-464 [1]
- `_apply_adapter_policy` 467-498 [1]
- `_copy_projection` 505-604 [2]
- `_copy_resolved_tables_to_derived` 607-671 [2]
- `_external_wal_digest` 674-688 [2]
- `build_derived_master_db` 691-767 [2]
- `_build_derived_master_db_locked` 770-1098 [2]

### `class CdbMasterAdapterError` (84-90) [1]
- `__init__` 87-90 [1]

### `class DerivedMasterDbResult` (93-122) [1]
- `to_dict` 109-122 [1]

### `class _ProjectionMismatch` (501-502) [1]

## Warnings
- Part 2 keeps a complete structural span at 606 lines (6 above the 600-line target; within the 10% semantic allowance). Byte and token limits remain enforced.
