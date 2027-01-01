# `src/alias_catalog.py` — 1923L | 77.0 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:b3cfa4300cd8
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `AliasCatalog` [3-4]

## Context
- **Imports:** `__future__`, `errno`, `hashlib`, `json`, `os`, `re`, `sqlite3`, `stat`, `threading`, `time`, `unicodedata`, `contextlib`, `dataclasses`, `datetime`, `pathlib`, `typing`, `.config`, `.glossary`, `.mdb`, `.path_safety`; 3 deferred
- **Classes (6):**
  - `AliasStoreError(ValueError)` L259-260 [1]
  - `UnitAliasRecord` L263-270 [1]
  - `AliasUnitCandidate` L273-281 [1]
  - `FeatureAliasSpec` L284-294 [1]
  - `AliasResolution` L297-340 [1]
  - `AliasCatalog` L1123-1899 [3-4]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-456.py.txt`](01_L1-456.py.txt) | 1-456 | 17.4 | module: `has_expansion`..`_compact_ascii_key` (9) |
| 2 | [`02_L457-924.py.txt`](02_L457-924.py.txt) | 457-924 | 18.3 | module: `_is_pure_kana`..`_coerce_unit_record` (20) |
| 3 | [`03_L925-1398.py.txt`](03_L925-1398.py.txt) | 925-1398 | 18.5 | module: `load_units_from_mdb`..`_load_catalog_definitions` (19) |
| 4 | [`04_L1399-1923.py.txt`](04_L1399-1923.py.txt) | 1399-1923 | 22.9 | AliasCatalog: `_build_layer2_and_layer3`..`resolve` (6) |

## Symbols

### `module`
- `_katakana_to_hiragana` 343-355 [1]
- `_transliterate_hiragana` 358-402 [1]
- `kana_to_romaji` 405-412 [1]
- `_fold_romaji_variants` 415-428 [1]
- `normalize_romaji` 431-440 [1]
- `_normalize_ascii_phrase` 443-445 [1]
- `_compact_ascii_key` 448-454 [1]
- `_is_pure_kana` 457-466 [2]
- `_strip_variant_suffix` 469-478 [2]
- `_contains_japanese` 481-482 [2]
- `_quote_ident` 485-486 [2]
- `_sqlite_ro_uri` 489-490 [2]
- `_default_user_aliases_path` 493-494 [2]
- `_user_alias_transaction_lock` 497-552 [2]
- `_normalize_str_list` 555-570 [2]
- `_normalize_positive_int_list` 576-589 [2]
- `_normalize_event_slug_list` 592-612 [2]
- `_validate_events_mapping` 615-651 [2]
- `_validate_catalog_payload` 654-722 [2]
- `_read_user_aliases_with_status` 725-748 [2]
- `load_user_aliases` 751-763 [2]
- `ensure_user_aliases_template` 766-786 [2]
- `_backup_corrupt_user_file` 789-796 [2]
- `_write_json_atomic` 799-809 [2]
- `save_user_alias_character` 812-854 [2]
- `delete_user_alias_character` 857-882 [2]
- `_coerce_unit_record` 885-922 [2]
- `load_units_from_mdb` 925-961 [3]
- `_detect_obfuscated_kana_column` 964-994 [3]
- `load_units_from_sqlite` 997-1120 [3]
  - `_progress` 1016-1019 [3]

### `class AliasStoreError` (259-260) [1]

### `class UnitAliasRecord` (263-270) [1]

### `class AliasUnitCandidate` (273-281) [1]

### `class FeatureAliasSpec` (284-294) [1]

### `class AliasResolution` (297-340) [1]
- prop `has_expansion` 319-325 [1]
- `to_dict` 327-340 [1]

### `class AliasCatalog` (1123-1899) [3-4]
- `__init__` 1126-1163 [3]
- prop `warnings` 1165-1167 [3]
- prop `packaged_payload` 1169-1171 [3]
- prop `user_payload` 1173-1175 [3]
- prop `user_warning` 1177-1179 [3]
- prop `feature_specs` 1181-1186 [3]
- `is_feature_phrase` 1188-1189 [3]
- `has_character_mapping` 1191-1202 [3]
- `enumerate_character_variants` 1204-1270 [3]
  - `_add_direct` 1227-1230 [3]
- `resolve_character_only` 1272-1274 [3]
- `from_mdb` 1276-1288 [3]
- `from_sqlite` 1290-1303 [3]
- `refresh_units` 1305-1307 [3]
- `_ensure_units_loaded` 1309-1319 [3]
- `_index_units` 1321-1377 [3]
- `_load_catalog_definitions` 1379-1397 [3]
- `_build_layer2_and_layer3` 1399-1490 [4]
- `_add_char_mapping` 1492-1507 [4]
- `_resolve_base_unit` 1509-1583 [4]
  - `_add_record` 1537-1540 [4]
- `_split_composite_query` 1585-1614 [4]
- `_build_glossary_hints` 1616-1629 [4]
- `resolve` 1631-1899 [4]
  - `_add_non_subsumed` 1812-1818 [4]
