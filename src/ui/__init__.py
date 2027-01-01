"""Modular Tkinter/ttk panel builders and controllers for Kyouka Asset Explorer.

Modules in this package must remain decoupled from ``src/gui.py`` and accept
explicit callbacks and pure capability profiles instead.
"""
from __future__ import annotations

from importlib import import_module

_EXPORTS = {
    "ANIM_INTERVAL_MS": "progress_telemetry",
    "CLOSE_ACTION_CANCEL_AND_EXIT": "tray_controller",
    "CLOSE_ACTION_EXIT": "tray_controller",
    "CLOSE_ACTION_MINIMIZE_TO_TRAY": "tray_controller",
    "CLOSE_ACTION_PROMPT_BUSY": "tray_controller",
    "ConnectionSignalCanvas": "progress_telemetry",
    "DEFAULT_CHILDREN_PAGE_SIZE": "explorer_tab",
    "DEFAULT_CHIP_GAP_PX": "explorer_tab",
    "DEFAULT_DONE_GIF_PATH": "completion_dialog",
    "DEFAULT_GRADIENT_SEGMENTS": "progress_telemetry",
    "DEFAULT_IDLE_RESET_SECONDS": "scroll_helper",
    "DEFAULT_INITIAL_BANNER_WRAPLENGTH": "explorer_tab",
    "DEFAULT_SCROLL_STEP_PX": "scroll_helper",
    "DEFAULT_TRAY_ICON_PATH": "tray_controller",
    "DEFAULT_UNITS_PER_NOTCH": "scroll_helper",
    "DownloadCompleteDialog": "completion_dialog",
    "DownloadRightPanelWidgets": "download_right_panel",
    "EXPLORER_ICON_KEYS": "explorer_icons",
    "ExplorerTabWidgets": "explorer_tab",
    "FilterOrigin": "explorer_tab",
    "GLOSSARY_ALIAS_SECTIONS": "glossary_aliases_panel",
    "GRADIENT_STOPS": "progress_telemetry",
    "GlossaryAliasRow": "glossary_aliases_panel",
    "GlossaryAliasesPanelWidgets": "glossary_aliases_panel",
    "GradientProgressBar": "progress_telemetry",
    "LOAD_MORE_PREFIX": "explorer_tab",
    "MAX_CHIP_WRAP_ROWS": "explorer_tab",
    "MAX_GIF_FRAMES": "completion_dialog",
    "MAX_GIF_SIZE": "completion_dialog",
    "MAX_ITEM_PAGE_SIZE": "explorer_tab",
    "MAX_VARIANT_CHIPS": "explorer_tab",
    "METADATA_EXPORT_DESCRIPTIONS": "metadata_footer",
    "METADATA_EXPORT_LABELS": "metadata_footer",
    "MetadataFooterWidgets": "metadata_footer",
    "PLACEHOLDER_PREFIX": "explorer_tab",
    "ProgressBarFacade": "progress_telemetry",
    "ProgressTelemetryFooter": "progress_telemetry",
    "SECTION_ALL": "glossary_aliases_panel",
    "SECTION_BUILTIN": "glossary_aliases_panel",
    "SECTION_EVENTS": "glossary_aliases_panel",
    "SECTION_OFFICIAL": "glossary_aliases_panel",
    "SECTION_USER": "glossary_aliases_panel",
    "SIGNAL_BAR_COLORS": "progress_telemetry",
    "SubtreeScrollController": "scroll_helper",
    "TRAY_ACTION_QUIT": "tray_controller",
    "TRAY_ACTION_RESTORE": "tray_controller",
    "TrayController": "tray_controller",
    "attach_subtree_mousewheel": "scroll_helper",
    "build_bordered_tree_frame": "explorer_tab",
    "build_completion_header": "completion_dialog",
    "build_download_right_panel": "download_right_panel",
    "build_explorer_tab": "explorer_tab",
    "build_glossary_alias_rows": "glossary_aliases_panel",
    "build_glossary_aliases_panel": "glossary_aliases_panel",
    "build_gradient_palette": "progress_telemetry",
    "build_metadata_footer": "metadata_footer",
    "build_progress_telemetry_footer": "progress_telemetry",
    "cdb_export_scope_code": "download_right_panel",
    "cdb_export_scope_label": "download_right_panel",
    "compute_banner_wraplength": "explorer_tab",
    "compute_chip_grid_layout": "explorer_tab",
    "compute_explorer_rowheight": "explorer_icons",
    "compute_gif_budget": "completion_dialog",
    "compute_icon_px": "explorer_icons",
    "compute_initial_sash": "explorer_tab",
    "filter_glossary_alias_rows": "glossary_aliases_panel",
    "flash_window": "tray_controller",
    "format_compact_bytes": "progress_telemetry",
    "is_sentinel_iid": "explorer_tab",
    "parse_load_more_iid": "explorer_tab",
    "format_elapsed_duration": "completion_dialog",
    "resolve_close_action": "tray_controller",
    "resolve_completion_attention": "tray_controller",
    "resolve_completion_output_dir": "completion_dialog",
}
__all__ = list(_EXPORTS)


def __getattr__(name: str):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{module}", __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
