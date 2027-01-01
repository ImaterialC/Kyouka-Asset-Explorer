# `src/ui/db_browser_tab.py` — 1776L | 67.9 KB | `python_ast` (valid) | Base: `6bfff3b` | sha256-lf:942b32fb2795
> Cite original lines (`orig_line = slice_start + local_line - 1`). Cross-slice: `DbBrowserTab` [1-4]

## Context
- **Imports:** `__future__`, `sys`, `tkinter`, `collections`, `contextlib`, `dataclasses`, `typing`, `.palette`, `.tooltips`
- **Classes (6):**
  - `DbTableQueryRequest` L27-37 [1]
  - `DbSqlRequest` L40-42 [1]
  - `DbCharacterMapRequest` L45-47 [1]
  - `DbTableExportRequest` L50-60 [1]
  - `DbSqlExportRequest` L63-68 [1]
  - `DbBrowserTab` L92-1763 [1-4]

## Slices

| # | Slice | Orig Lines | KB | Span |
|---:|---|---:|---:|---|
| 1 | [`01_L1-423.py.txt`](01_L1-423.py.txt) | 1-423 | 15.9 | module: `_format_size`..`_build_table_subtab` (11) |
| 2 | [`02_L424-872.py.txt`](02_L424-872.py.txt) | 424-872 | 17.7 | DbBrowserTab: `_build_sql_subtab`..`set_sql_error` (12) |
| 3 | [`03_L873-1325.py.txt`](03_L873-1325.py.txt) | 873-1325 | 17.4 | DbBrowserTab: `set_character_map`..`_export_table_csv` (34) |
| 4 | [`04_L1326-1776.py.txt`](04_L1326-1776.py.txt) | 1326-1776 | 16.9 | DbBrowserTab: `_export_sql_csv`..`dispose` (14) |

## Symbols

### `module`
- `_format_size` 71-76 [1]
- `_mono_font` 79-80 [1]
- `_write_readonly_text` 83-89 [1]

### `class DbTableQueryRequest` (27-37) [1]

### `class DbSqlRequest` (40-42) [1]

### `class DbCharacterMapRequest` (45-47) [1]

### `class DbTableExportRequest` (50-60) [1]

### `class DbSqlExportRequest` (63-68) [1]

### `class DbBrowserTab` (92-1763) [1-4]
- `__init__` 95-173 [1]
- prop `is_disposed` 175-177 [1]
- prop `active_unit_id` 179-181 [1]
- `_watch` 183-185 [1]
- `_add_tooltip` 187-189 [1]
- `_build_top_toolbar` 191-229 [1]
- `_build_main_panes` 231-287 [1]
- `_build_table_subtab` 289-422 [1]
- `_build_sql_subtab` 424-507 [2]
- `_build_character_subtab` 509-599 [2]
- `_attach_tooltips` 601-666 [2]
- `_sync_controls` 668-725 [2]
- `_set_button_state` 727-732 [2]
- `_notify_user_info` 734-741 [2]
- `_notify_user_error` 743-750 [2]
- `set_db_available` 755-795 [2]
- `set_overview` 797-818 [2]
- `set_table_page` 820-846 [2]
- `set_sql_result` 848-865 [2]
- `set_sql_error` 867-871 [2]
- `set_character_map` 873-914 [3]
- `set_status_error` 916-920 [3]
- `_schedule_table_filter` 925-934 [3]
- `_populate_table_sidebar` 936-957 [3]
- `_select_sidebar_table_silently` 959-969 [3]
- `_on_table_tree_select` 971-980 [3]
- `_on_column_filter_edit` 982-984 [3]
- `_open_table` 986-1018 [3]
- `_current_page_size` 1020-1025 [3]
- `_dispatch_table_query` 1027-1044 [3]
- `_apply_table_filters` 1046-1047 [3]
- `_on_hide_empty_toggled` 1049-1051 [3]
- `_on_page_size_changed` 1053-1055 [3]
- `_prev_page` 1057-1059 [3]
- `_next_page` 1061-1063 [3]
- `_toggle_sort` 1065-1073 [3]
- `_on_data_row_selected` 1075-1085 [3]
- `_display_row_detail` 1087-1092 [3]
- `_clear_tree` 1097-1107 [3]
- `_cancel_data_render` 1109-1116 [3]
- `_cancel_sql_render` 1118-1125 [3]
- `_render_data_grid` 1127-1166 [3]
  - `_insert_batch` 1150-1164 [3]
- `_render_sql_grid` 1168-1194 [3]
  - `_insert_batch` 1184-1192 [3]
- `_handle_refresh_click` 1199-1203 [3]
- `_on_sql_ctrl_return` 1205-1207 [3]
- `_submit_sql` 1209-1217 [3]
- `_record_sql_history` 1219-1232 [3]
- `_on_sql_history_selected` 1234-1240 [3]
- `_submit_character_lookup` 1242-1250 [3]
- `_load_prev_character` 1252-1257 [3]
- `_load_next_character` 1259-1264 [3]
- `_export_unit_jsonl` 1266-1275 [3]
- `_on_related_table_double_click` 1277-1292 [3]
- `_export_table_csv` 1297-1324 [3]
- `_export_sql_csv` 1326-1346 [4]
- `_create_aux_window` 1351-1373 [4]
  - `_close` 1361-1362 [4]
  - `_on_destroy` 1364-1367 [4]
- `_detach_aux_traces` 1375-1380 [4]
- `_close_aux_window` 1382-1390 [4]
- `close_aux_windows` 1392-1395 [4]
- `open_quick_find` 1397-1462 [4]
  - `_refresh` 1425-1441 [4]
  - `_choose` 1443-1454 [4]
- `_submit_global_search` 1464-1472 [4]
- `show_global_search_popup` 1474-1521 [4]
  - `_open_hit` 1508-1518 [4]
- `_request_schema` 1523-1527 [4]
- `show_schema_popup` 1529-1576 [4]
- `_open_follow_value_picker` 1578-1656 [4]
  - `_dispatch` 1637-1645 [4]
- `show_value_references_popup` 1658-1719 [4]
  - `_jump` 1702-1716 [4]
- `_on_destroy` 1724-1726 [4]
- `dispose` 1728-1763 [4]
