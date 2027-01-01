# `src/intent_resolver.py` — 2009L | 82.1 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:c14d1eaec442
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `IntentResolver` [3-4]

## Context
- **Imports:** `__future__`, `json`, `re`, `sqlite3`, `stat`, `unicodedata`, `dataclasses`, `pathlib`, `typing`, `.path_safety`, `.alias_catalog`, `.config`, `.mdb`
- **Classes (7):**
  - `FacetSpec` L108-118 [1]
  - `CharacterVariantInfo` L279-288 [1]
  - `EventRegistryEntry` L291-306 [1]
  - `DerivedCdnPatterns` L309-352 [1]
  - `IntentResolution` L355-395 [1]
  - `_LazyMasterDbCache` L569-999 [2]
  - `IntentResolver` L1002-1981 [3-4]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-492.py.txt`](01_L1-492.py.txt) | 1-492 | 15.3 | module: `has_who_patterns`..`_is_playable_unit_id` (9) |
| 2 | [`02_L493-1001.py.txt`](02_L493-1001.py.txt) | 493-1001 | 22.5 | module: `_build_variant_reverse_map`..`_populate` (9) |
| 3 | [`03_L1002-1396.py.txt`](03_L1002-1396.py.txt) | 1002-1396 | 17.1 | IntentResolver: `__init__`..`_build_event_patterns` (14) |
| 4 | [`04_L1397-2009.py.txt`](04_L1397-2009.py.txt) | 1397-2009 | 27.3 | IntentResolver: `resolve_intent`..`_resolve_character_intent` (2) |

## Symbols

### `module`
- `_sqlite_ro_uri` 398-399 [1]
- `_is_raw_path_or_filename` 402-410 [1]
- `_extract_edge_ascii_facet` 413-431 [1]
- `_extract_facet_and_rarity_tokens` 434-472 [1]
- `detect_query_facet` 475-486 [1]
- `_is_playable_unit_id` 489-490 [1]
- `_build_variant_reverse_map` 493-515 [2]
- `_format_variant_info` 518-547 [2]
- `_load_packaged_event_aliases` 550-566 [2]

### `class FacetSpec` (108-118) [1]

### `class CharacterVariantInfo` (279-288) [1]

### `class EventRegistryEntry` (291-306) [1]

### `class DerivedCdnPatterns` (309-352) [1]
- prop `has_who_patterns` 332-341 [1]
- prop `has_event_patterns` 343-352 [1]

### `class IntentResolution` (355-395) [1]
- prop `variant_reset_signature` 392-395 [1]

### `class _LazyMasterDbCache` (569-999) [2]
- `__init__` 572-590 [2]
- `ensure_loaded` 592-599 [2]
- `_detect_source_label` 601-604 [2]
- `_load_from_mdb` 606-628 [2]
  - `_query` 622-623 [2]
  - `_cols` 625-626 [2]
- `_load_from_sqlite` 630-681 [2]
  - `_progress` 643-646 [2]
  - `_query` 663-664 [2]
  - `_cols` 666-670 [2]
- `_populate` 683-999 [2]

### `class IntentResolver` (1002-1981) [3-4]
- `__init__` 1005-1041 [3]
- prop `alias_catalog` 1043-1045 [3]
- prop `warnings` 1047-1050 [3]
- prop `db_available` 1052-1055 [3]
- prop `db_source_label` 1057-1060 [3]
- prop `db_table_notices` 1062-1065 [3]
- `_load_curated_events` 1067-1138 [3]
- `_ensure_db_ready` 1140-1160 [3]
- `get_all_event_entries` 1162-1165 [3]
- `_lookup_events` 1167-1227 [3]
  - `_add` 1175-1179 [3]
- `_extract_facet_and_rarity` 1229-1236 [3]
- `_is_char_vs_event_collision` 1238-1248 [3]
- `_build_character_patterns` 1250-1346 [3]
- `_build_event_patterns` 1348-1395 [3]
- `resolve_intent` 1397-1748 [4]
- `_resolve_character_intent` 1750-1981 [4]

## Warnings
- Part 4 keeps a complete structural span at 613 lines (13 above the 600-line target; within the 10% semantic allowance). Byte and token limits remain enforced.
