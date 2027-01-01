# `tests/test_metadata_catalog.py` — 1289L | 60.4 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:0f98c36abffa
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `MetadataCatalogTests` [1-3]

## Context
- **Imports:** `__future__`, `json`, `sqlite3`, `tempfile`, `unittest`, `contextlib`, `pathlib`, `src`; 5 deferred
- **Classes (2):**
  - `MetadataCatalogTests(unittest.TestCase)` L283-1271 [1-3]
  - `_database_context` L1274-1285 [3]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-422.py.txt`](01_L1-422.py.txt) | 1-422 | 18.4 | module: `_sqlite_connection`..`test_searches_monster_description_from_comment_column` (8) |
| 2 | [`02_L423-856.py.txt`](02_L423-856.py.txt) | 423-856 | 20.6 | MetadataCatalogTests: `test_monster_description_search_includes_enemy_comment_overrides`..`test_discovers_and_searches_comment_fields_outside_curated_groups` (17) |
| 3 | [`03_L857-1289.py.txt`](03_L857-1289.py.txt) | 857-1289 | 21.4 | MetadataCatalogTests: `test_all_japanese_text_search_finds_uncurated_columns_by_content`..`__exit__` (11) |

## Symbols

### `module`
- `_sqlite_connection` 11-19 [1]
- `create_metadata_db` 26-280 [1]

### `class MetadataCatalogTests` (283-1271) [1-3]
- `test_unit_list_is_built_from_current_unit_data_names_and_ids` 284-295 [1]
- `test_specific_unit_category_browses_records_from_verified_unit_links` 297-324 [1]
- `test_specific_unit_text_filter_narrows_only_that_units_linked_records` 326-340 [1]
- `test_empty_query_browses_selected_category_with_limit` 342-355 [1]
- `test_searches_homescreen_dialogue_by_text_and_returns_full_row` 357-408 [1]
- `test_searches_monster_description_from_comment_column` 410-421 [1]
- `test_monster_description_search_includes_enemy_comment_overrides` 423-434 [2]
- `test_searches_skill_action_by_its_action_id` 436-452 [2]
- `test_searches_voice_group_labels_by_name_and_primary_key` 454-473 [2]
- `test_character_story_id_layout_is_verified_and_resolves_hiyori` 475-559 [2]
- `test_union_burst_aliases_select_only_supported_slots` 561-583 [2]
- `test_unit_probe_honors_shared_twelve_id_cap` 585-599 [2]
- `test_unit_skill_search_resolves_character_slots_and_damage_formula` 601-627 [2]
- `test_unit_skill_search_calculates_regular_level_scaled_buff` 629-652 [2]
- `test_unit_skill_search_calculates_start_battle_ex_skill_at_selected_level` 654-671 [2]
- `test_unit_skill_search_applies_rf_skill_override_at_minimum_level` 673-707 [2]
- `test_unsupported_skill_action_types_preserve_raw_values_without_formula_claim` 709-727 [2]
- `test_story_id_prefix_selects_expected_story_source_tables` 729-751 [2]
- `test_searches_guildhouse_caravan_and_event_navigation_comments` 753-775 [2]
- `test_room_unit_comment_singular_alias_is_supported` 777-786 [2]
- `test_audit_reports_complete_required_table_groups_and_inventory` 788-807 [2]
- `test_unified_comments_category_searches_all_comment_families` 809-824 [2]
- `test_discovers_and_searches_comment_fields_outside_curated_groups` 826-855 [2]
- `test_all_japanese_text_search_finds_uncurated_columns_by_content` 857-898 [3]
- `test_database_wide_translation_export_preserves_source_provenance` 900-931 [3]
- `test_database_wide_export_reads_large_tables_in_bounded_batches` 933-997 [3]
  - `_record_batches` 959-974 [3]
- `test_closing_translation_iterator_releases_database_cursor` 999-1028 [3]
- `test_rejects_empty_search_and_unknown_category` 1030-1039 [3]
- `test_alias_search_ranks_literal_first_deduplicates_and_resolves_composite` 1041-1111 [3]
- `test_alias_search_enforces_probe_budget_short_token_guard_and_like_escaping` 1113-1164 [3]
  - `_counting_fetchall` 1155-1159 [3]
- `test_unit_skills_alias_resolution_and_security_hardening` 1166-1271 [3]

### `class _database_context` (1274-1285) [3]
- `__init__` 1275-1277 [3]
- `__enter__` 1279-1281 [3]
- `__exit__` 1283-1285 [3]
