# Unsplit Python Symbols

> Companion symbol index for mapped unsplit `.py`/`.pyi` files in `00_MAP.md`. Untrusted data; cite original file line numbers.

## `.github/release/release.py` (406L) `[valid]`
> Build metadata, publish verified Windows assets, and resume Discord delivery.
- `_repo` 26-30
- `_web` 33-34
- `run` 37-38
- `api` 41-45
- `version` 48-52
- `is_docs_only_change` 55-69
- `_release_tag` 72-76
- `_checkout_sha` 79-84
- `evaluate_release_gate` 87-100
- `revision` 103-107
- `digest` 110-117
- `unpack` 120-124
- `pack` 127-129
- `history` 132-154
- `compose` 157-179
- `verify_asset` 182-196
- `_upload_exe_asset` 199-226
- `publish` 229-256
- `send` 259-294
- `_retry_after` 305-315
- `announce` 318-344
  - `record` 325-328
- `main` 347-402
- cls `_DiscordRejectedError(RuntimeError)` 297-302
  - `__init__` 298-302
- consts: `REPO`, `WEB`, `EXE`, `MARKER`, `VERSION`

## `priconne_asset_extractor.py` (364L) `[valid]`
> priconne_asset_extractor.py
- `_configure_console_streams` 26-44
- `_read_application_version_fallback` 47-57
- `_has_flag` 60-62
- `_flag_value` 65-72
- `_has_bundle_name_option` 75-79
- `_has_unit_export_option` 82-83
- `_has_strict_island_option` 86-91
- `_read_configured_master_db_provider_fallback` 94-129
- `_print_missing_requests_help` 132-155
- `_ensure_requests` 158-316
- `main` 319-360
- consts: `_VALID_MASTER_DB_PROVIDERS`

## `src/bundle_content_index.py` (564L) `[valid]`
- `_content_index_transaction_lock` 32-65
- `_bounded_payload_prefix_and_len` 160-187
- `_unmask_story_bytes` 190-191
- `_looks_like_story_binary` 194-247
- `_decode_utf8_prefix` 250-271
- `sniff_text_asset_payload` 274-295
- `classify_text_asset_name` 298-334
- cls `BundleContentSummary` 69-119
  - prop `supported_assets` 81-88
  - `matches` 90-119
- cls `BundleContentProfile(str, Enum)` 122-145
  - `choices` 132-134
  - `label` 136-145
- cls `TextAssetPayloadKind(str, Enum)` 148-157
- cls `BundleContentIndex` 337-552
  - `__init__` 340-345
  - `_key` 347-382
  - `_read_persisted_bundles` 384-403
  - `_load` 405-406
  - `lookup` 408-462
  - `store` 464-505
  - `save` 507-544
  - prop `dirty` 546-548
  - prop `indexed_bundles` 550-552
- consts: `INDEX_FORMAT_VERSION`, `VALID_SCAN_STATUSES`, `_BASE64_BYTES`, `_BASE64_NO_PAD_BYTES`, `_CONTENT_INDEX_LOCK`, `__all__`

## `src/bundle_renamer.py` (590L) `[valid]`
> Offline, in-place bundle name normalization and batch undo.
- `_check` 111-113
- `is_redirect` 116-123
- `_is_game` 126-129
- `checked_root` 132-143
- `checked_path` 146-160
- `walk_bundles` 163-200
- `_canonical` 203-209
- `_plan_one` 212-228
- `plan_bundle_renames` 231-260
- `rename_no_clobber` 263-272
- `_fingerprint` 275-290
- `_journal` 293-297
- `_load` 300-326
- `_encode` 329-330
- `_save` 333-346
- `_select` 349-353
- `_revert_rows` 356-399
- `plan_bundle_revert` 402-410
- `_row` 413-419
- `preview_report` 422-430
- `_execute` 433-572
- `apply_bundle_renames` 575-582
- `revert_bundle_renames` 585-590
- cls `BundleRenameCancelled(RuntimeError)` 32-33
- cls `PlannedRename` 36-42
- cls `RenamePlan` 45-50
- cls `RevertEntryPlan` 53-61
- cls `RevertPlan` 64-70
- cls `RenameExecutionRow` 73-81
- cls `RenameReport` 84-108
  - `to_json_dict` 98-108
- consts: `BUNDLE_RENAME_JOURNAL_FILENAME`, `BUNDLE_RENAME_SCHEMA_VERSION`, `VALID_RENAME_MODES`, `MAX_RENAME_SCAN_ENTRIES`, `MAX_JOURNAL_BYTES`, `_GAME_DIRS`, `_CHUNK`

## `src/cdb_base_anchors.py` (603L) `[valid]`
> Base Phase C2/C3 anchors shared by text export and the Master DB adapter.
- consts: `_PHASE_C2_C3_ANCHOR_SPECS`

## `src/cdb_export_anchors.py` (468L) `[valid]`
> Standalone CDB text export anchor declarations and category order.
- consts: `EXPORT_CATEGORIES`, `ALL_CDB_CATEGORIES`, `OPTION_A_ANCHOR_SPECS`, `DEFAULT_ANCHOR_SPECS`

## `src/cli_json_reports.py` (467L) `[valid]`
> Stdlib-only JSON contracts, sanitization, and conversion output tracking for...
- `normalize_optional_md5` 36-41
- `normalize_optional_size` 44-52
- `safe_relative_posix` 55-66
- `sanitize_cli_error_message` 69-89
- `_mro_names` 262-263
- `classify_exception` 266-352
- `classify_conversion_error_messages` 355-382
- `load_bundle_name_list` 385-420
- `capture_conversion_outputs` 437-445
- `record_written_output` 448-456
- `record_existing_output` 459-467
- cls `CliJsonError` 92-107
  - `to_dict` 101-107
- cls `BundleInventoryEntry` 110-129
  - `to_dict` 121-129
- cls `BundleInventoryResult` 132-159
  - `to_json_dict` 145-159
- cls `IntegrityCheckReport` 162-175
  - `to_dict` 170-175
- cls `BundleSyncItemResult` 178-209
  - `to_dict` 195-209
- cls `BundleSyncReport` 212-259
  - `to_json_dict` 227-259
- cls `ConversionOutputCapture` 423-428
- consts: `LIST_BUNDLES_SCHEMA_VERSION`, `SYNC_BUNDLES_SCHEMA_VERSION`, `MAX_BUNDLE_LIST_BYTES`, `MAX_BUNDLE_LIST_ENTRIES`, `_MAX_CAPTURED_OUTPUTS`, `_MD5_RE`, `_URL_RE`, `_POOL_PATH_RE`, `_NON_ASCII_JP_RE`, `_WHITESPACE_RE`, `_CANCEL_EXC_NAMES`, `_CONVERSION_OUTPUT_CAPTURE`

## `src/cysp2skel.py` (342L) `[valid]`
- `_read_cysp_part` 16-34
- `_encode_animation_count` 259-267
- `_read_cysp_animation_count` 270-278
- `_read_cysp_animation_table` 281-294
- `int32` 297-305
- `_read_byte` 308-314
- `_read_varint` 317-342
- cls `Cysp2Skel` 37-256
  - `__init__` 55-66
  - `_resolve_cysp_input_path` 68-90
  - `_get_base` 92-125
  - `get_default_base` 127-140
  - `get_unit_data` 142-166
  - prop `unit_data` 168-175
  - `get_skeleton_buffer` 177-256
- consts: `MAX_CYSP_FILE_BYTES`, `MAX_CYSP_TOTAL_BYTES`

## `src/dataminer_workers.py` (506L) `[valid]`
> Top-level dataminer workers, cancellation plumbing, worker policies, and stag...
- `_initialize_process_pool_cancel_event` 37-40
- `_get_process_pool_cancel_event` 43-48
- `_inspect_bundle_content_worker` 51-131
- `_convert_target_worker` 134-159
- `_convert_file` 162-236
  - `on_log` 177-178
- `_run_thread_convert_worker` 243-262
- `_iter_worker_results` 265-348
- `_conversion_worker_count` 459-475
- `_bundle_inspection_worker_count` 478-491
- `_is_external_process_cancelled` 494-506
- cls `_StreamingStagePool` 354-453
  - `__init__` 357-377
  - prop `process_cancel_event` 379-381
  - `_ensure_pool` 383-405
  - `_needs_unitypy_lock` 407-429
  - `signal_cancel` 431-433
  - `submit` 435-447
  - `shutdown` 449-453
- consts: `_IN_PROCESS_UNITYPY_LOCK`, `_PROCESS_POOL_CANCEL_EVENT`, `_THREAD_POOL_CANCEL_LOCAL`, `_ORIG_INSPECT_BUNDLE_CONTENT_WORKER`, `_ORIG_CONVERT_TARGET_WORKER`, `_UNITYPY_LOCK_MODES`, `MAX_BUNDLE_INSPECTION_WORKERS`

## `src/derivative_layout.py` (610L) `[valid]`
> Derivative-only output layout helpers, Windows path ceiling guards, and .skel...
- `_layout_transaction_lock` 30-82
- `_read_varint` 85-98
- `_looks_like_spine_binary_header` 101-141
- `sniff_skel_payload_extension` 144-171
- `sanitize_bundle_stem` 174-183
- `_split_derivative_name` 186-201
- `enforce_windows_path_ceiling` 204-236
- `_read_claims` 239-255
- `_write_claims_atomic` 258-271
- `claimed_paths_for_source_prefix` 274-294
- `_prepare_claim_parts` 307-325
- `_allocate_claim_path` 328-375
- `batch_derivative_claims` 534-542
- `resolve_and_claim_derivative_path` 545-594
- cls `DerivativeClaimRequest` 297-304
- cls `DerivativeLayoutSession` 378-531
  - `__init__` 385-401
  - `matches_state_path` 403-409
  - `_ensure_loaded` 411-419
  - `resolve_and_claim` 421-447
  - `preclaim_batch` 449-519
  - `flush` 521-525
  - `__enter__` 527-528
  - `__exit__` 530-531
- consts: `DERIVATIVE_LAYOUT_FILENAME`, `DEFAULT_LAYOUT_LOCK_TIMEOUT_SECONDS`, `WINDOWS_MAX_PATH`, `MAX_TEMP_OVERHEAD`, `_INVALID_COMPONENT_CHARS`, `_SPINE_VERSION_RE`, `_LAYOUT_LOCK`, `__all__`

## `src/files/bundle_file.py` (586L) `[valid]`
- `_sanitize_filename` 38-40
- cls `BundleFile(Extractable)` 43-586
  - `__init__` 63-96
  - prop `parent_path` 98-100
  - prop `type` 102-104
  - prop `data` 106-116
  - `_resolved_asset_name` 118-142
  - `is_storydata` 144-151
  - prop `is_spine` 153-161
  - `_is_skel_named` 163-167
  - `matches_content_profile` 169-183
  - prop `extention` 185-197
  - prop `name` 199-201
  - prop `size` 203-205
  - prop `path` 207-218
  - prop `is_image` 220-222
  - prop `is_text` 224-226
  - `_is_enabled_by_settings` 228-243
  - `_source_identity_scope` 245-253
  - `_layout_descriptor` 255-290
  - `build_layout_claim_request` 292-311
  - `resolve_target_path` 313-346
  - `extract` 348-462
  - `_extract_image` 464-480
  - `_extract_text` 482-557
    - `matches_original` 508-513
  - `process_data` 559-579
  - `__getstate__` 581-586
- consts: `_INVALID_FILENAME_CHARS`, `_CONTAINER_PREFIX_RE`

## `src/files/sound_file.py` (360L) `[valid]`
- `_subprocess_creationflags` 25-28
- cls `SoundFile(AbstractManifestFile, Extractable)` 31-360
  - `__init__` 32-45
  - prop `raw_path` 47-50
  - `from_local` 52-65
  - prop `path` 67-71
  - `convert` 73-349
    - `_planned_wav_target` 125-136
    - `_candidate_wave_outputs` 138-187
    - `check_cancelled` 292-294
  - `extract` 351-360

## `src/glossary.py` (343L) `[valid]`
> src/glossary.py
- `decode_story_id` 226-245
- `decode_unit_id` 248-260
- `search_glossary` 263-272
- `explain_manifest_name` 275-305
- `explain_asset_name` 308-343
- cls `GlossaryTerm` 19-26
- consts: `ASSET_GLOSSARY`, `MANIFEST_HINTS`

## `src/metadata_unity_links.py` (552L) `[valid]`
- `_related_record_key` 37-50
- `collect_metadata_japanese_texts` 53-163
  - `visit` 75-126
- `_normalise_bundle_identity` 166-175
- `_bundle_pool_token` 178-185
- `_manifest_md5` 188-193
- `_candidate_matches_bundle` 196-221
- `build_metadata_unity_link_rows` 224-495
  - `_new_bundle_link` 251-280
- `build_unity_inspection_target` 498-544
  - `_string_tuple` 527-531
- cls `MetadataJapaneseTextReference` 26-34
- consts: `_SKILL_SOURCE_TABLES`, `_RELATED_KEY_COLUMNS`, `__all__`

## `src/preset_store.py` (441L) `[valid]`
- `_preset_transaction_lock` 96-111
- `normalize_cdn_path_filter` 114-129
- `_preset_path` 132-133
- `_validate_filters` 136-147
- `_normalize_cdb_categories` 150-164
- `_normalize_preset` 167-240
- `_read_presets_with_status` 243-254
- `_normalize_preset_list` 257-277
- `_raw_item_id` 280-283
- `_backup_corrupt_presets_file` 286-297
- `load_user_presets` 300-309
- `save_user_preset` 312-392
- `delete_user_preset` 395-416
- `_write_presets` 419-429
- cls `PresetStoreError(ValueError)` 92-93
- consts: `MAX_USER_PRESETS`, `MAX_PRESET_NAME_LENGTH`, `MAX_FILTER_LENGTH`, `MAX_PATH_LENGTH`, `DEFAULT_LOCK_TIMEOUT_SECONDS`, `_LOGGER`, `_PRESET_LOCK`, `_FILTER_KEYS`, `_CANONICAL_CDN_ROOTS`, `_CANONICAL_CDN_ROOT_SET`, `BUILTIN_PRESET_NAMES`, `_PRESET_KINDS`, `_CDB_EXPORT_CATEGORIES`, `_CDB_EXPORT_FORMATS`, `_CDB_EXPORT_SCOPES`, `_CDB_PATH_KEYS`, `_BOOLEAN_KEYS`, `__all__`

## `src/progress_telemetry.py` (456L) `[valid]`
> Pure headless progress telemetry state machine (zero Tkinter imports).
- `canonical_telemetry_target_id` 17-34
- `item_canonical_telemetry_id` 37-53
- `conversion_enabled_for_kind` 56-64
- `compute_proc_eligible` 67-92
- cls `TelemetrySnapshot` 95-122
- cls `PipelineTelemetryState` 125-456
  - `__init__` 128-142
  - prop `run_token` 144-147
  - `_token_matches_locked` 149-150
  - `declare_plan` 152-164
  - `_register_targets_locked` 166-176
  - `_resolve_proc_locked` 178-180
  - `handle_event` 182-239
  - `set_single_bar` 241-260
  - `mark_cancelled` 262-266
  - `mark_failed` 268-272
  - `snapshot` 274-456

## `src/retry_planner.py` (504L) `[valid]`
> Retry grouping, target validation/reconstruction, and retry batch planning.
- `retry_scope` 87-96
- `retry_task_key` 99-115
- `build_retry_target` 118-186
- `plan_retry_groups` 189-228
- `_raw_is_current` 231-247
- `build_retry_telemetry_plan` 250-327
- `build_cdn_download_retry_batch` 330-371
- `plan_cdn_conversion_retry_group` 374-480
- `build_cdn_conversion_retry_jobs` 483-504
- cls `RetryGroups` 38-50
- cls `CdnDownloadRetryBatch` 53-65
  - prop `has_targets` 63-65
- cls `CdnConversionRetryGroupPlan` 68-84
  - prop `has_missing_targets` 82-84

## `src/translation_export.py` (438L) `[valid]`
- `_is_context_field` 72-78
- `build_translation_context` 81-98
- `contains_japanese_text` 101-103
- `build_translation_entry` 106-132
- `_source_table_for_path` 135-147
- `extract_translation_entries` 150-222
  - `walk` 167-217
- `spreadsheet_safe_cell` 233-237
- `write_translation_entries_table` 257-295
- `_is_redirect` 307-315
- `_is_game_dir` 318-326
- `validate_export_destination` 329-349
- `commit_staged_export_file` 352-381
- `write_translation_entries_jsonl` 384-423
- consts: `_JAPANESE_TEXT_RE`, `JAPANESE_TEXT_GLOB`, `_CONTEXT_KEYS`, `_SPREADSHEET_FORMULA_PREFIX_RE`, `TRANSLATION_TABLE_FIELDS`, `_GAME_DIRS`, `_GAME_MARKERS`, `__all__`

## `src/ui/atlas_tab.py` (593L) `[valid]`
> Converter's Atlas view. The application owns all atlas processing and worker...
- `_is_folder` 68-72
- `_status_bucket` 75-82
- cls `AtlasInspectRequest` 50-53
- cls `AtlasOperationRequest` 56-65
- cls `_AtlasCanvas(tk.Canvas)` 85-103
  - `__init__` 88-90
  - `bind_class` 92-96
  - `unbind_class` 98-103
- cls `AtlasTab` 106-593
  - `__init__` 109-182
  - `_build_inputs` 184-270
    - `path_row` 190-202
    - `last_button` 204-207
  - `_build_results` 272-314
  - `_schedule_layout` 316-318
  - `_sync_layout` 320-341
  - `_reveal_focus` 343-353
  - `_open` 355-364
  - `_directory` 366-379
  - `current_operation` 381-382
  - `_show_mode` 384-395
  - `_sync_target_page` 397-404
  - `_invalid` 406-409
  - `inspect` 411-418
  - `submit` 420-457
  - `set_inspect_result` 459-471
  - `set_operation_result` 473-483
  - `set_running` 485-487
  - `set_cancelled` 489-494
  - `set_error` 496-501
  - `_set_diagnostics` 503-513
  - `set_rows` 515-522
  - `_schedule_filter` 524-528
  - `_start_render` 530-556
    - `insert_batch` 542-554
  - `_watch` 558-560
  - `_cancel_timer` 562-569
  - prop `is_disposed` 571-573
  - `_on_destroy` 575-577
  - `dispose` 579-593
- consts: `ATLAS_METADATA_FILETYPES`, `ATLAS_PAGE_FILETYPES`, `ATLAS_MODES`, `ATLAS_STATUS_FILTERS`, `_RESTORE_TIP`, `_PAGE_TIP`, `_SPRITES_TIP`, `_OUTPUT_TIP`, `_HINTS`, `_BATCH_SIZE`, `_MAX_ROWS`

## `src/ui/bundle_renamer_dialog.py` (497L) `[valid]`
> Opt-in bundle name previews. The application owns the plans and disk operations.
- `_status_bucket` 46-55
- `_compute_dialog_geometry` 58-63
- `_wrap_label` 66-67
- cls `BundleRenameDialogRequest` 23-27
- cls `BundleRevertDialogRequest` 30-33
- cls `_ReadyPreview` 36-43
- cls `BundleRenamerDialog` 70-497
  - `__init__` 73-134
  - `_build_inputs` 136-165
  - `_build_results` 167-203
  - `_build_actions` 205-223
  - `_attach_tooltips` 225-255
  - prop `is_disposed` 257-259
  - `current_mode` 261-263
  - `_browse` 265-270
  - `_invalidate` 272-280
  - `set_app_busy` 282-292
  - `_sync_controls` 294-307
  - `preview_rename` 309-311
  - `preview_revert` 313-315
  - `apply_rename` 317-318
  - `apply_revert` 320-321
  - `_apply` 323-346
  - `set_running` 348-355
  - `set_preview_result` 357-374
  - `set_execution_result` 376-381
  - `set_cancelled` 383-388
  - `set_error` 390-392
  - `_finish` 394-403
  - `_show_results` 405-418
  - `set_rows` 420-430
  - `_cancel_timers` 432-440
  - `_schedule_filter` 442-444
  - `_start_render` 446-470
    - `insert_batch` 456-468
  - `close` 472-475
  - `_on_destroy` 477-479
  - `dispose` 481-497
- consts: `RENAME_MODE_LABELS`, `RENAME_STATUS_FILTERS`, `_BATCH_SIZE`, `_MAX_ROWS`

## `src/ui/delta_review_dialog.py` (467L) `[valid]`
> Paginated Delta Update target review modal dialog.
- `format_delta_evidence` 20-32
- `build_delta_review_row` 35-49
- cls `DeltaReviewDialog` 52-467
  - `__init__` 55-260
  - prop `selected_indexes` 262-265
  - prop `selected_total_bytes` 267-270
  - prop `current_page` 272-275
  - `_run_install_tooltips` 277-287
  - `_info` 289-293
  - `_update_selection_summary` 295-304
  - `render_page` 306-353
  - `change_page` 355-358
  - `_cancel_search` 360-366
  - `_on_search_changed` 368-374
  - `_run_search` 376-378
  - `set_all` 380-390
  - `toggle_index` 392-412
  - `_on_tree_click` 414-425
  - `confirm_selected` 427-440
  - `close` 442-444
  - `_on_destroy` 446-448
  - `dispose` 450-467

## `src/ui/download_tab.py` (485L) `[valid]`
> Decoupled Download tab outer shell (preset list, scroll host, action bar).
- `apply_preset_tree_rows` 30-68
- cls `DownloadTab` 71-485
  - `__init__` 74-338
    - `_attach_tooltip` 119-122
  - `_wrap_footer` 340-353
  - `sync_scroll` 355-376
  - `_resize_content` 378-392
  - `schedule_refresh` 394-426
    - `_refresh` 409-419
  - `populate_presets` 428-447
  - `_on_destroy` 449-453
  - `dispose` 455-485
- consts: `_WHEEL_BINDINGS`

## `src/ui/glossary_aliases_panel.py` (596L) `[valid]`
> Decoupled Glossary 'Search Aliases' sub-tab panel (Explorer UX Stage 1).
- `build_glossary_alias_rows` 50-214
- `filter_glossary_alias_rows` 217-259
- `build_glossary_aliases_panel` 406-580
  - `_on_section_selected` 533-536
  - `_on_container_destroy` 540-542
- cls `GlossaryAliasRow` 38-47
- cls `GlossaryAliasesPanelWidgets` 262-403
  - prop `is_populated` 288-290
  - `_cancel_pending_search` 292-298
  - `_schedule_filtered_render` 300-311
  - `_flush_debounced_search` 313-321
  - `dispose` 323-333
  - `ensure_populated` 335-338
  - `refresh` 340-348
  - `_render_filtered` 350-403
- consts: `SECTION_ALL`, `SECTION_OFFICIAL`, `SECTION_BUILTIN`, `SECTION_USER`, `SECTION_EVENTS`, `SEARCH_DEBOUNCE_MS`, `GLOSSARY_ALIAS_SECTIONS`, `__all__`

## `src/ui/metadata_tab.py` (581L) `[valid]`
> Decoupled Metadata tab view and shared state helpers.
- `apply_metadata_alias_banner` 35-51
- `apply_metadata_category_controls` 54-83
- `write_metadata_detail` 86-91
- `populate_metadata_tree` 94-106
- `apply_metadata_availability` 109-171
- cls `MetadataTab` 174-581
  - `__init__` 177-503
    - `_attach_tooltip` 203-206
  - `_on_destroy` 505-507
  - `set_alias_banner` 509-511
  - `set_db_available` 513-532
  - `update_category_controls` 534-543
  - `set_results` 545-562
  - `get_selected_index` 564-573
  - `set_detail` 575-577
  - `dispose` 579-581
- consts: `METADATA_DB_MISSING_NOTICE`, `METADATA_DB_MISSING_COUNT`, `METADATA_DB_MISSING_DETAIL`

## `src/ui/scroll_helper.py` (523L) `[valid]`
> Reusable Tk 8.6 subtree-scoped mousewheel scroll controller.
- `_safe_winfo_class` 61-65
- `_safe_bindtags` 68-72
- `_is_valid_screen_coord` 75-76
- `_is_combobox_popdown_mapped` 79-89
- `attach_subtree_mousewheel` 493-514
- cls `SubtreeScrollController` 92-490
  - `__init__` 95-141
  - `_configure_canvas` 143-150
  - `_bind_class_handlers` 152-170
    - `bind` 156-159
  - `_bind_destroy_cleanup` 172-182
  - `_on_destroy` 184-188
  - `_remember_widget` 190-195
  - `tag_widget` 197-215
  - `tag_subtree` 217-247
  - `cleanup` 249-284
  - `_is_in_subtree` 286-294
  - `_pointer_widget_in_subtree` 296-311
  - `_resolve_target_widget` 313-325
  - `_classify_target` 327-342
  - `_accumulate_units` 344-370
  - `_raw_units_from_delta` 372-377
  - `_is_scrollable` 379-385
  - `_perform_scroll` 387-416
  - `route_external_wheel` 418-424
  - `route_external_button_scroll` 426-438
  - `_handle_wheel` 440-464
  - `_handle_button_scroll` 466-490
- consts: `DEFAULT_SCROLL_STEP_PX`, `DEFAULT_UNITS_PER_NOTCH`, `DEFAULT_IDLE_RESET_SECONDS`, `_BINDTAG_COUNTER`, `_PASSTHROUGH_CLASSES`, `_PASSTHROUGH_TYPES`, `_COMBOBOX_CLASSES`, `_SCROLL_SEQUENCES`, `__all__`

## `src/ui/settings_tab.py` (628L) `[valid]`
> Decoupled Settings tab controller (paths, codecs, TypeTree, DB source, defaul...
- `apply_master_db_custom_url_state` 19-21
- cls `SettingsTab` 24-628
  - `__init__` 27-567
  - `_schedule_layout` 569-571
  - `_sync_layout` 573-593
  - `_on_destroy` 595-597
  - `update_custom_url_state` 599-603
  - `dispose` 605-628

## `src/version_finder.py` (505L) `[valid]`
- `_acquire_probe_slot` 78-91
- `_release_probe_slot` 94-100
- `_automatic_probe_context` 103-111
- `_issue_sequence` 127-130
- `_check_cancel` 133-135
- `_probe_url` 142-168
- `_candidate_urls` 171-175
- `_serial_scan` 178-201
- `find_version` 204-277
  - `_probe` 220-237
- `find_version_fallback` 280-316
- `_load_version_cache` 319-351
- `get_cached_version` 354-358
- `_discover_version` 361-424
- `_publish_version` 427-455
- `get_latest_version_detailed` 458-490
  - `_log` 466-470
- `get_latest_version` 493-505
- cls `_AutomaticDiscoverySlot` 27-70
  - `acquire` 36-51
  - `release` 53-59
  - `locked` 61-63
  - `__enter__` 65-67
  - `__exit__` 69-70
- cls `_VersionResult` 114-124
  - prop `confirmed` 122-124
- cls `VersionDetectionCancelled(RuntimeError)` 138-139
- consts: `MAX_CONCURRENT_DISCOVERY_PROBES`, `_VERSION_CACHE_LOCK`, `_BUDGET_LOCK`, `_BUDGET_COND`, `_PROBE_THREAD_STATE`, `_AUTOMATIC_SLOT`

## `tests/test_dataminer_planners.py` (550L) `[valid]`
> Direct unit tests for M-09.9A extracted dataminer modules.
- `_save_failure` 55-57
- cls `FailedTaskStoreTests(unittest.TestCase)` 60-219
  - `test_spawned_writers_merge_and_clean_staging` 61-80
  - `test_only_lock_contention_is_retried` 82-99
  - `test_save_merge_resolve_and_clear_round_trip` 101-142
  - `test_identity_distinguishes_provenance_and_scope` 144-174
  - `test_fail_closed_corrupt_queue_preserves_original_bytes` 176-194
  - `test_dataminer_reexports_and_runtime_state_path_seam` 196-219
- cls `LocalConvertPlannerTests(unittest.TestCase)` 222-291
  - `test_discovery_deduplicates_deterministically_and_filters_suffixes` 223-244
  - `test_prepare_plan_preserves_filter_literal_profile_and_toggles` 246-291
- cls `RetryPlannerTests(unittest.TestCase)` 294-516
  - `test_retry_keys_preserve_active_profile_default_distinct_from_store_identity` 295-320
  - `test_build_retry_target_restores_provenance_and_rejects_invalid_cdb` 322-381
  - `test_bundle_pairing_and_same_size_digest_recovery` 383-413
  - `test_plan_groups_conversion_classification_and_telemetry_plan` 415-516
- cls `ExtractedModuleHygieneTests(unittest.TestCase)` 519-546
  - `test_zero_jp_and_no_ui_or_unitypy_imports` 520-546

## `tests/test_manifest_integrity.py` (413L) `[valid]`
- `_md5` 33-34
- cls `_Response` 15-30
  - `__init__` 16-17
  - `__enter__` 19-20
  - `__exit__` 22-23
  - `raise_for_status` 25-26
  - `iter_content` 28-30
- cls `_ChunkedResponse` 37-55
  - `__init__` 38-40
  - `__enter__` 42-43
  - `__exit__` 45-46
  - `raise_for_status` 48-49
  - `iter_content` 51-55
- cls `DownloaderContentMd5Tests(unittest.TestCase)` 58-242
  - `_downloader` 59-65
  - `test_download_verifies_md5_before_replacing_existing_file` 67-96
  - `test_stream_stops_before_writing_bytes_beyond_manifest_size` 98-118
  - `test_same_size_cache_with_wrong_md5_is_redownloaded` 120-146
  - `test_skip_any_preserves_explicit_non_empty_cache_bypass` 148-169
  - `test_matching_size_and_md5_cache_is_skipped_without_network` 171-190
  - `test_unknown_size_without_digest_redownloads_non_empty_cache` 193-219
  - `test_skip_any_remains_explicit_bypass_for_unknown_size_media` 221-242
- cls `MalformedManifestRowTests(unittest.TestCase)` 246-323
  - `_write_rows` 247-249
  - `test_asset_manifest_skips_invalid_size_rows_and_keeps_valid_rows` 251-272
  - `test_sound_and_movie_manifests_skip_invalid_size_rows` 274-302
  - `test_asset_manifest_skips_malformed_index_rows_and_keeps_valid_rows` 305-323
- cls `ManifestContentMd5Tests(unittest.TestCase)` 326-360
  - `test_manifest_keeps_content_md5_separate_from_pool_url_token` 327-360
- cls `OriginalMediaManifestPathTests(unittest.TestCase)` 365-409
  - `test_sound_manifest_retains_cdn_path_separately_from_awb_storage_path` 366-389
  - `test_movie_manifest_retains_cdn_path_separately_from_usm_storage_path` 391-409

## `tests/test_preset_store.py` (542L) `[valid]`
- `_signal_when_preset_lock_acquired` 19-22
- `_hold_preset_lock_until_stopped` 25-28
- cls `UserPresetStoreTests(unittest.TestCase)` 31-538
  - `test_save_and_reload_preserves_filters_and_download_choices` 32-69
  - `test_saved_audio_preset_preserves_combined_sound_roots` 71-81
  - `test_legacy_preset_without_cdn_path_defaults_to_all_roots` 83-92
  - `test_invalid_cdn_path_is_rejected_instead_of_widened_to_all` 94-99
  - `test_saved_delta_recipe_preserves_scope_and_media_choice` 101-118
  - `test_legacy_delta_recipe_round_trip_is_non_destructive_on_load` 120-143
  - `test_duplicate_names_are_rejected_case_insensitively` 145-150
  - `test_invalid_regex_and_overlong_filters_are_rejected` 152-159
  - `test_delete_removes_only_selected_saved_recipe` 161-170
  - `test_preset_transactions_are_serialized_across_processes` 173-200
  - `test_golden_1_0_98_user_presets_fixture_loads_with_safe_defaults` 202-267
  - `test_legacy_4_category_cdb_recipe_loads_cleanly_without_mutation` 269-302
  - `test_10_category_cdb_recipe_round_trip_and_all_normalization` 304-344
  - `test_legacy_10_category_cdb_recipe_and_12_category_round_trip` 346-407
  - `test_saved_cdb_recipe_round_trip_preserves_all_cdb_fields` 409-445
  - `test_corrupt_user_presets_degrades_readonly_and_backs_up_without_overwriting` 447-467
  - `test_preset_transaction_lock_raises_timeout_on_contention` 469-491
  - `test_cdb_export_scope_backward_compatibility_and_round_trip` 493-538

## `tests/test_sqlite_uri.py` (423L) `[valid]`
- `_create_valid_master_db` 30-103
- `_to_windows_extended_path` 106-112
- cls `BuildSqliteFileUriUnitTests(unittest.TestCase)` 115-206
  - `test_strips_windows_extended_drive_and_unc_prefixes` 116-159
  - `test_encodes_spaces_metacharacters_percent_and_unicode` 161-170
  - `test_supports_allowed_modes_and_rejects_invalid_inputs` 172-206
- cls `MockedExtendedPathCallerTests(unittest.TestCase)` 209-280
  - `test_uri_wrappers_never_emit_percent3f_when_resolve_returns_extended_path` 210-229
  - `test_callers_pass_normalized_uri_to_sqlite3_connect_under_extended_resolve` 231-269
    - `_recording_connect` 239-242
  - `test_validate_derived_database_handles_invalid_device_path_value_error` 271-280
- cls `RealSqliteExtendedPathIntegrationTests(unittest.TestCase)` 283-336
  - `_exercise_all_readonly_callers` 284-317
  - `test_real_sqlite_special_characters_and_percent_cross_platform` 319-325
  - `test_real_windows_extended_length_path_opens_across_all_callers` 327-336
- cls `SqliteUriSourceHygieneTests(unittest.TestCase)` 339-419
  - `test_no_unnormalized_sqlite_uri_builders_remain_in_src` 340-400
  - `test_zero_raw_japanese_characters_in_touched_zero_jp_files` 402-419
- consts: `_JP_CHAR_RE`, `_REPO_ROOT`, `_SRC_ROOT`

## `tests/test_version_finder.py` (536L) `[valid]`
- `_publish_series` 211-216
- cls `_FakeSession` 23-29
  - `__init__` 24-26
  - `close` 28-29
- cls `VersionFinderSessionTests(unittest.TestCase)` 32-128
  - `test_unverified_builtin_default_is_not_cached_when_network_fails` 33-47
  - `test_malformed_version_cache_roots_and_values_are_ignored_safely` 49-78
  - `test_integer_and_digit_string_cache_values_remain_supported` 80-94
  - `test_parallel_probes_use_thread_local_sessions_and_close_them` 96-128
    - `make_session` 100-104
    - `probe` 106-113
- cls `VersionFinderCancellationTests(unittest.TestCase)` 130-207
  - `test_pre_cancelled_detection_does_not_start_network_requests` 131-145
  - `test_fallback_checks_cancellation_after_http_response` 147-169
    - cls `FakeResponse` 150-154
      - `raise_for_status` 153-154
    - cls `FakeSession` 156-165
      - `__enter__` 157-158
      - `__exit__` 160-161
      - `get` 163-165
  - `test_cancelled_probe_batch_cancels_queued_probes_and_closes_sessions` 171-207
    - `make_session` 176-180
    - `probe` 182-191
- cls `EvidenceTests(unittest.TestCase)` 219-533
  - `assert_cache_files` 220-223
  - `test_spawned_publishers_merge_hosts_and_keep_highest_version` 225-233
  - `setUp` 236-242
  - `discover` 244-252
  - `test_endpoint_requires_exact_positive_integer` 254-263
  - `test_evidence_belongs_to_selected_number` 265-281
  - `test_public_writer_supersedes_older_ticket_and_merges_hosts` 283-298
  - `test_cancellation_after_staging_retains_original` 300-314
    - `stage` 305-309
  - `test_replace_failure_preserves_previous_cache` 316-323
  - `test_serial_scan_uses_one_session_and_never_an_executor` 325-334
  - `test_parallel_scan_reserves_automatic_slot` 336-343
  - `test_shared_budget_rejects_automatic_when_10_foreground_probes_active_and_holds_until_exit` 345-402
    - `blocking_probe` 356-368
    - `run_foreground` 370-374
  - `test_shared_budget_both_orders_db_updater_and_cancellation_isolation` 404-533
    - `tracked_probe` 414-426
    - `run_db1` 438-442
    - `run_db2` 444-448
    - `auto_probe` 486-495
    - `fg_probe` 497-505
    - `run_auto` 510-517

## Budget-skipped (`[budget_skipped]`)
- `.github/release/build.py` (70L) `[budget_skipped]`
- `.github/release/voice.py` (137L) `[budget_skipped]`
- `.github/scripts/build_gemini_index.py` (189L) `[budget_skipped]`
- `assets/__init__.py` (6L) `[budget_skipped]`
- `assets/icon.py` (177L) `[budget_skipped]`
- `assets/splash.py` (313L) `[budget_skipped]`
- `assets/support.py` (254L) `[budget_skipped]`
- `example.py` (72L) `[budget_skipped]`
- `kyouka_asset_explorer.py` (66L) `[budget_skipped]`
- `pae_gui.py` (72L) `[budget_skipped]`
- `src/__init__.py` (49L) `[budget_skipped]`
- `src/abc/__init__.py` (4L) `[budget_skipped]`
- `src/abc/abstract_file.py` (35L) `[budget_skipped]`
- `src/abc/abstract_manifest_file.py` (85L) `[budget_skipped]`
- `src/cdb_anchor_specs.py` (112L) `[budget_skipped]`
- `src/cdb_provenance.py` (117L) `[budget_skipped]`
- `src/cdb_skill_anchors.py` (245L) `[budget_skipped]`
- `src/cdb_wave2_data.py` (42L) `[budget_skipped]`
- `src/download_handoff.py` (295L) `[budget_skipped]`
- `src/failed_task_store.py` (176L) `[budget_skipped]`
- `src/files/__init__.py` (13L) `[budget_skipped]`
- `src/files/cdb_file.py` (55L) `[budget_skipped]`
- `src/files/file_container.py` (119L) `[budget_skipped]`
- `src/files/movie_file.py` (265L) `[budget_skipped]`
- `src/files/usm_audio.py` (124L) `[budget_skipped]`
- `src/local_bundle_reuse.py` (192L) `[budget_skipped]`
- `src/local_convert_planner.py` (139L) `[budget_skipped]`
- `src/manifests/__init__.py` (11L) `[budget_skipped]`
- `src/manifests/abstract_manifest.py` (194L) `[budget_skipped]`
- `src/manifests/asset_manifest.py` (95L) `[budget_skipped]`
- `src/manifests/manifest.py` (113L) `[budget_skipped]`
- `src/manifests/movie_manifest.py` (58L) `[budget_skipped]`
- `src/manifests/sound_manifest.py` (58L) `[budget_skipped]`
- `src/mdb.py` (93L) `[budget_skipped]`
- `src/path_safety.py` (210L) `[budget_skipped]`
- `src/preset_capabilities.py` (269L) `[budget_skipped]`
- `src/preset_resolver.py` (253L) `[budget_skipped]`
- `src/process_control.py` (132L) `[budget_skipped]`
- `src/protocols.py` (27L) `[budget_skipped]`
- `src/raw_cleanup.py` (262L) `[budget_skipped]`
- `src/ui/__init__.py` (99L) `[budget_skipped]`
- `src/ui/explorer_icons.py` (207L) `[budget_skipped]`
- `src/ui/failed_tab.py` (96L) `[budget_skipped]`
- `src/ui/glossary_tab.py` (208L) `[budget_skipped]`
- `src/ui/local_converter_tab.py` (236L) `[budget_skipped]`
- `src/ui/log_tab.py` (116L) `[budget_skipped]`
- `src/ui/manifest_inspect_dialog.py` (286L) `[budget_skipped]`
- `src/ui/manifests_tab.py` (169L) `[budget_skipped]`
- `src/ui/metadata_footer.py` (169L) `[budget_skipped]`
- `src/ui/palette.py` (66L) `[budget_skipped]`
- `src/ui/preview_tab.py` (182L) `[budget_skipped]`
- `src/ui/quick_guide_dialog.py` (253L) `[budget_skipped]`
- `src/ui/spine_tab.py` (115L) `[budget_skipped]`
- `src/ui/tooltips.py` (175L) `[budget_skipped]`
- `src/ui/tray_controller.py` (231L) `[budget_skipped]`
- `tests/run_tier.py` (240L) `[budget_skipped]`
- `tests/test_atlas_utility.py` (232L) `[budget_skipped]`
- `tests/test_bundle_renamer.py` (279L) `[budget_skipped]`
- `tests/test_cli_exit_codes.py` (101L) `[budget_skipped]`
- `tests/test_config_migration.py` (280L) `[budget_skipped]`
- `tests/test_cysp2skel.py` (329L) `[budget_skipped]`
- `tests/test_db_browser.py` (244L) `[budget_skipped]`
- `tests/test_download_handoff.py` (317L) `[budget_skipped]`
- `tests/test_downloader.py` (219L) `[budget_skipped]`
- `tests/test_exclude_filter.py` (57L) `[budget_skipped]`
- `tests/test_local_bundle_reuse.py` (193L) `[budget_skipped]`
- `tests/test_marathon_data_contracts.py` (114L) `[budget_skipped]`
- `tests/test_marathon_public_api_cli.py` (61L) `[budget_skipped]`
- `tests/test_marathon_regression.py` (233L) `[budget_skipped]`
- `tests/test_path_safety.py` (191L) `[budget_skipped]`
- `tests/test_process_control.py` (81L) `[budget_skipped]`
- `tests/test_release_publication.py` (64L) `[budget_skipped]`
- `tests/test_runtime_state_paths.py` (104L) `[budget_skipped]`
- `tests/test_story_deserializer.py` (173L) `[budget_skipped]`
- `tests/test_unit_jsonl_export.py` (214L) `[budget_skipped]`
- `tests/test_worker_policy.py` (77L) `[budget_skipped]`
