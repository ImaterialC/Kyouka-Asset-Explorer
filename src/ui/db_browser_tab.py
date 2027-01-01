"""Decoupled Master DB Browser & Character Map view.

Strictly isolated under G-09: imports only stdlib, Tkinter/ttk, ``.palette``,
and ``.tooltips``. All SQLite I/O, thread dispatch, and settings resolution are
owned by the application layer.
"""
from __future__ import annotations

import sys
import tkinter as tk
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from tkinter import filedialog, messagebox, ttk
from typing import Any

from .palette import COLORS
from .tooltips import HoverTooltip

PAGE_SIZE_CHOICES: tuple[int, ...] = (50, 100, 250, 500, 1000)
DEFAULT_PAGE_SIZE = 100
MAX_SQL_HISTORY = 20
_BATCH_SIZE = 200
_MAX_TREE_ROWS = 5_000


@dataclass(frozen=True)
class DbTableQueryRequest:
    table_name: str
    page: int = 0
    page_size: int = DEFAULT_PAGE_SIZE
    search: str = ""
    column_filter_text: str = ""
    sort_column: str | None = None
    sort_desc: bool = False
    hide_empty_cols: bool = False
    exact_column_filter: tuple[str, str] | None = None


@dataclass(frozen=True)
class DbSqlRequest:
    sql: str


@dataclass(frozen=True)
class DbCharacterMapRequest:
    query: str


@dataclass(frozen=True)
class DbTableExportRequest:
    table_name: str
    destination: str
    search: str = ""
    column_filter_text: str = ""
    sort_column: str | None = None
    sort_desc: bool = False
    visible_columns: tuple[str, ...] | None = None
    overwrite: bool = True
    exact_column_filter: tuple[str, str] | None = None


@dataclass(frozen=True)
class DbSqlExportRequest:
    destination: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    overwrite: bool = True


def _format_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MiB"
    if size_bytes >= 1024:
        return f"{size_bytes / 1024:.1f} KiB"
    return f"{size_bytes} B"


def _mono_font() -> tuple[str, int]:
    return ("Consolas", 9) if sys.platform == "win32" else ("Monospace", 9)


def _write_readonly_text(widget: tk.Text, content: str) -> None:
    widget.configure(state="normal")
    try:
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
    finally:
        widget.configure(state="disabled")


class DbBrowserTab:
    """Own the read-only DB Browser widgets, popups, history, and A-17 cleanup."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_refresh_overview: Callable[[], None],
        on_query_table: Callable[[DbTableQueryRequest], None],
        on_load_schema: Callable[[str], None],
        on_find_references: Callable[[str, str, str | None], None],
        on_global_search: Callable[[str], None],
        on_run_sql: Callable[[DbSqlRequest], None],
        on_load_character: Callable[[DbCharacterMapRequest], None],
        on_export_table_csv: Callable[[DbTableExportRequest], None],
        on_export_sql_csv: Callable[[DbSqlExportRequest], None],
        on_export_unit_jsonl: Callable[[int], None] | None = None,
        pick_save_file: Callable[..., str] | None = None,
        notify_info: Callable[[str, str], None] | None = None,
        notify_error: Callable[[str, str], None] | None = None,
        colors: Mapping[str, str] = COLORS,
    ) -> None:
        self._on_refresh_overview = on_refresh_overview
        self._on_query_table = on_query_table
        self._on_load_schema = on_load_schema
        self._on_find_references = on_find_references
        self._on_global_search = on_global_search
        self._on_run_sql = on_run_sql
        self._on_load_character = on_load_character
        self._on_export_table_csv = on_export_table_csv
        self._on_export_sql_csv = on_export_sql_csv
        self._on_export_unit_jsonl = on_export_unit_jsonl
        self._pick_save_file = pick_save_file or filedialog.asksaveasfilename
        self._notify_info = notify_info
        self._notify_error = notify_error
        self._colors = colors

        self._disposed = False
        self._db_available = False
        self._suppress_table_select = False
        self._trace_bindings: list[tuple[tk.Variable, str]] = []
        self._tooltips: list[HoverTooltip] = []
        self._aux_windows: dict[str, tk.Toplevel] = {}
        self._aux_traces: dict[str, list[tuple[tk.Variable, str]]] = {}
        self._exact_column_filter: tuple[str, str] | None = None
        self._suppress_col_filter_edit = False

        self._table_filter_after_id: str | None = None
        self._data_render_after_id: str | None = None
        self._sql_render_after_id: str | None = None
        self._data_render_gen = 0
        self._sql_render_gen = 0

        self._tables: tuple[tuple[str, int, int], ...] = ()
        self._selected_table: str | None = None
        self._current_page = 0
        self._page_count = 0
        self._total_rows = 0
        self._sort_column: str | None = None
        self._sort_desc = False
        self._all_columns: tuple[str, ...] = ()
        self._visible_columns: tuple[str, ...] = ()
        self._full_rows: tuple[tuple[str, ...], ...] = ()

        self._sql_history: list[str] = []
        self._last_sql_columns: tuple[str, ...] = ()
        self._last_sql_rows: tuple[tuple[str, ...], ...] = ()

        self._current_unit_id: int | None = None
        self._prev_unit_id: int | None = None
        self._next_unit_id: int | None = None

        self.frame = ttk.Frame(parent, padding=(4, 2))
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)

        self._build_top_toolbar()
        self._build_main_panes()
        self._attach_tooltips()
        self._sync_controls()

        self.frame.bind("<Destroy>", self._on_destroy, add="+")

    @property
    def is_disposed(self) -> bool:
        return self._disposed

    @property
    def active_unit_id(self) -> int | None:
        return self._current_unit_id

    def _watch(self, variable: tk.Variable, callback: Callable[..., None]) -> None:
        token = variable.trace_add("write", callback)
        self._trace_bindings.append((variable, token))

    def _add_tooltip(self, widget: tk.Widget, text: str) -> None:
        tip = HoverTooltip(widget, lambda _event, msg=text: msg, delay_ms=90)
        self._tooltips.append(tip)

    def _build_top_toolbar(self) -> None:
        bar = ttk.Frame(self.frame, style="Card.TFrame", padding=(4, 2))
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        bar.columnconfigure(0, weight=1)

        self.db_summary_var = tk.StringVar(
            master=self.frame,
            value="Open DB Browser or click Refresh to inspect the active Master DB.",
        )
        self.db_summary_label = ttk.Label(
            bar,
            textvariable=self.db_summary_var,
            style="Card.TLabel",
            width=1,
            anchor="w",
        )
        self.db_summary_label.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.btn_refresh_db = ttk.Button(
            bar, text="Refresh", command=self._handle_refresh_click
        )
        self.btn_refresh_db.grid(row=0, column=1, padx=(0, 4))

        self.btn_quick_find = ttk.Button(
            bar, text="Quick Find", command=self.open_quick_find
        )
        self.btn_quick_find.grid(row=0, column=2, padx=(0, 6))

        self.global_search_var = tk.StringVar(master=self.frame)
        self.global_search_entry = ttk.Entry(
            bar, textvariable=self.global_search_var, width=14
        )
        self.global_search_entry.grid(row=0, column=3, padx=(0, 4))
        self.global_search_entry.bind("<Return>", lambda _event: self._submit_global_search())

        self.btn_global_search = ttk.Button(
            bar, text="Search All", command=self._submit_global_search
        )
        self.btn_global_search.grid(row=0, column=4)

    def _build_main_panes(self) -> None:
        self.main_paned = ttk.Panedwindow(self.frame, orient="horizontal")
        self.main_paned.grid(row=1, column=0, sticky="nsew")

        # Left pane: filterable table sidebar
        left_pane = ttk.Frame(self.main_paned, width=190)
        left_pane.columnconfigure(0, weight=1)
        left_pane.rowconfigure(1, weight=1)

        self.table_filter_var = tk.StringVar(master=self.frame)
        self.table_filter_entry = ttk.Entry(
            left_pane, textvariable=self.table_filter_var, width=18
        )
        self.table_filter_entry.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 3))
        self._watch(self.table_filter_var, self._schedule_table_filter)

        self.table_tree = ttk.Treeview(
            left_pane,
            columns=("table", "rows"),
            show="headings",
            selectmode="browse",
            height=5,
        )
        self.table_tree.heading("table", text="Table")
        self.table_tree.heading("rows", text="Rows")
        self.table_tree.column("table", width=120, minwidth=95, anchor="w", stretch=True)
        self.table_tree.column("rows", width=55, minwidth=45, anchor="e", stretch=False)
        table_scroll = ttk.Scrollbar(
            left_pane, orient="vertical", command=self.table_tree.yview
        )
        self.table_tree.configure(yscrollcommand=table_scroll.set)
        self.table_tree.grid(row=1, column=0, sticky="nsew")
        table_scroll.grid(row=1, column=1, sticky="ns")
        self.table_tree.bind("<<TreeviewSelect>>", self._on_table_tree_select)

        # Right pane: inner Section.TNotebook with Table / SQL Console / Character Map
        right_pane = ttk.Frame(self.main_paned)
        right_pane.columnconfigure(0, weight=1)
        right_pane.rowconfigure(0, weight=1)

        self.workspace_notebook = ttk.Notebook(right_pane, style="Section.TNotebook")
        self.workspace_notebook.grid(row=0, column=0, sticky="nsew")

        self.table_subtab = ttk.Frame(self.workspace_notebook, padding=(3, 2))
        self.sql_subtab = ttk.Frame(self.workspace_notebook, padding=(3, 2))
        self.char_subtab = ttk.Frame(self.workspace_notebook, padding=(3, 2))

        self._build_table_subtab()
        self._build_sql_subtab()
        self._build_character_subtab()

        self.workspace_notebook.add(self.table_subtab, text="Table")
        self.workspace_notebook.add(self.sql_subtab, text="SQL Console")
        self.workspace_notebook.add(self.char_subtab, text="Character Map")

        self.main_paned.add(left_pane, weight=0)
        self.main_paned.add(right_pane, weight=1)

    def _build_table_subtab(self) -> None:
        tab = self.table_subtab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        # Row 0: search + column filter + Apply + hide empty
        row0 = ttk.Frame(tab)
        row0.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        row0.columnconfigure(1, weight=1)
        row0.columnconfigure(3, weight=2)

        ttk.Label(row0, text="Search:").grid(row=0, column=0, sticky="w", padx=(0, 3))
        self.row_search_var = tk.StringVar(master=self.frame)
        self.row_search_entry = ttk.Entry(row0, textvariable=self.row_search_var, width=11)
        self.row_search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6))
        self.row_search_entry.bind("<Return>", lambda _event: self._apply_table_filters())

        ttk.Label(row0, text="Col:").grid(row=0, column=2, sticky="w", padx=(0, 3))
        self.col_filter_var = tk.StringVar(master=self.frame)
        self._watch(self.col_filter_var, self._on_column_filter_edit)
        self.col_filter_entry = ttk.Entry(row0, textvariable=self.col_filter_var, width=15)
        self.col_filter_entry.grid(row=0, column=3, sticky="ew", padx=(0, 6))
        self.col_filter_entry.bind("<Return>", lambda _event: self._apply_table_filters())

        self.btn_apply_table_filter = ttk.Button(
            row0, text="Filter", command=self._apply_table_filters
        )
        self.btn_apply_table_filter.grid(row=0, column=4, padx=(0, 6))

        self.hide_empty_var = tk.BooleanVar(master=self.frame, value=False)
        self.hide_empty_check = ttk.Checkbutton(
            row0,
            text="Hide 0/empty",
            variable=self.hide_empty_var,
            command=self._on_hide_empty_toggled,
        )
        self.hide_empty_check.grid(row=0, column=5, sticky="w")

        # Row 1: page size + pagination + Schema / Follow / CSV
        row1 = ttk.Frame(tab)
        row1.grid(row=1, column=0, sticky="ew", pady=(0, 2))
        row1.columnconfigure(4, weight=1)

        self.page_size_var = tk.StringVar(master=self.frame, value=str(DEFAULT_PAGE_SIZE))
        self.page_size_combo = ttk.Combobox(
            row1,
            textvariable=self.page_size_var,
            values=[str(v) for v in PAGE_SIZE_CHOICES],
            state="readonly",
            width=5,
        )
        self.page_size_combo.grid(row=0, column=0, padx=(0, 4))
        self.page_size_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self._on_page_size_changed(), add="+"
        )

        self.btn_prev_page = ttk.Button(row1, text="Prev", command=self._prev_page)
        self.btn_prev_page.grid(row=0, column=1, padx=(0, 3))

        self.page_info_var = tk.StringVar(master=self.frame, value="Select a table")
        self.page_info_label = ttk.Label(
            row1, textvariable=self.page_info_var, style="Muted.TLabel"
        )
        self.page_info_label.grid(row=0, column=2, padx=(2, 4))

        self.btn_next_page = ttk.Button(row1, text="Next", command=self._next_page)
        self.btn_next_page.grid(row=0, column=3, padx=(0, 6))

        ttk.Frame(row1).grid(row=0, column=4, sticky="ew")

        self.btn_schema = ttk.Button(row1, text="Schema", command=self._request_schema)
        self.btn_schema.grid(row=0, column=5, padx=(0, 4))

        self.btn_follow_value = ttk.Button(
            row1, text="Follow", command=self._open_follow_value_picker
        )
        self.btn_follow_value.grid(row=0, column=6, padx=(0, 4))

        self.btn_export_table_csv = ttk.Button(
            row1, text="CSV...", command=self._export_table_csv
        )
        self.btn_export_table_csv.grid(row=0, column=7)

        # Row 2: vertical paned table + compact row details
        self.table_paned = ttk.Panedwindow(tab, orient="vertical")
        self.table_paned.grid(row=2, column=0, sticky="nsew")

        grid_box = ttk.Frame(self.table_paned)
        grid_box.columnconfigure(0, weight=1)
        grid_box.rowconfigure(0, weight=1)

        self.data_tree = ttk.Treeview(
            grid_box,
            columns=(),
            show="headings",
            selectmode="browse",
            height=4,
        )
        data_y = ttk.Scrollbar(grid_box, orient="vertical", command=self.data_tree.yview)
        data_x = ttk.Scrollbar(grid_box, orient="horizontal", command=self.data_tree.xview)
        self.data_tree.configure(yscrollcommand=data_y.set, xscrollcommand=data_x.set)
        self.data_tree.grid(row=0, column=0, sticky="nsew")
        data_y.grid(row=0, column=1, sticky="ns")
        data_x.grid(row=1, column=0, sticky="ew")
        self.data_tree.bind("<<TreeviewSelect>>", self._on_data_row_selected)

        detail_box = ttk.Frame(self.table_paned)
        detail_box.columnconfigure(0, weight=1)
        detail_box.rowconfigure(0, weight=1)

        self.row_detail_text = tk.Text(
            detail_box,
            height=2,
            wrap="word",
            bg=self._colors["input_bg"],
            fg=self._colors["text"],
            insertbackground=self._colors["text"],
            relief="flat",
            font=_mono_font(),
            state="disabled",
        )
        detail_y = ttk.Scrollbar(
            detail_box, orient="vertical", command=self.row_detail_text.yview
        )
        self.row_detail_text.configure(yscrollcommand=detail_y.set)
        self.row_detail_text.grid(row=0, column=0, sticky="nsew")
        detail_y.grid(row=0, column=1, sticky="ns")
        _write_readonly_text(
            self.row_detail_text,
            "Select a table row to inspect all columns (including hidden 0/empty columns).",
        )

        self.table_paned.add(grid_box, weight=3)
        self.table_paned.add(detail_box, weight=1)

    def _build_sql_subtab(self) -> None:
        tab = self.sql_subtab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        editor_box = ttk.Frame(tab)
        editor_box.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        editor_box.columnconfigure(0, weight=1)

        self.sql_text = tk.Text(
            editor_box,
            height=3,
            wrap="word",
            bg=self._colors["input_bg"],
            fg=self._colors["text"],
            insertbackground=self._colors["text"],
            relief="flat",
            font=_mono_font(),
        )
        sql_edit_y = ttk.Scrollbar(editor_box, orient="vertical", command=self.sql_text.yview)
        self.sql_text.configure(yscrollcommand=sql_edit_y.set)
        self.sql_text.grid(row=0, column=0, sticky="ew")
        sql_edit_y.grid(row=0, column=1, sticky="ns")
        self.sql_text.insert("1.0", "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name LIMIT 25;")
        self.sql_text.bind("<Control-Return>", self._on_sql_ctrl_return)

        sql_bar = ttk.Frame(tab)
        sql_bar.grid(row=1, column=0, sticky="ew", pady=(0, 3))
        sql_bar.columnconfigure(3, weight=1)

        self.btn_run_sql = ttk.Button(
            sql_bar, text="Run SQL", style="Primary.TButton", command=self._submit_sql
        )
        self.btn_run_sql.grid(row=0, column=0, padx=(0, 4))

        self.sql_history_var = tk.StringVar(master=self.frame, value="")
        self.sql_history_combo = ttk.Combobox(
            sql_bar,
            textvariable=self.sql_history_var,
            state="readonly",
            values=(),
            width=20,
        )
        self.sql_history_combo.grid(row=0, column=1, padx=(0, 4))
        self.sql_history_combo.bind(
            "<<ComboboxSelected>>", self._on_sql_history_selected, add="+"
        )

        self.btn_export_sql_csv = ttk.Button(
            sql_bar, text="CSV...", command=self._export_sql_csv
        )
        self.btn_export_sql_csv.grid(row=0, column=2, padx=(0, 6))

        self.sql_status_var = tk.StringVar(
            master=self.frame,
            value="Read-only SQL console (Ctrl+Enter to execute).",
        )
        self.sql_status_label = ttk.Label(
            sql_bar,
            textvariable=self.sql_status_var,
            style="Muted.TLabel",
            width=1,
            anchor="w",
        )
        self.sql_status_label.grid(row=0, column=3, sticky="ew")

        result_box = ttk.Frame(tab)
        result_box.grid(row=2, column=0, sticky="nsew")
        result_box.columnconfigure(0, weight=1)
        result_box.rowconfigure(0, weight=1)

        self.sql_tree = ttk.Treeview(
            result_box,
            columns=(),
            show="headings",
            selectmode="browse",
            height=4,
        )
        sql_y = ttk.Scrollbar(result_box, orient="vertical", command=self.sql_tree.yview)
        sql_x = ttk.Scrollbar(result_box, orient="horizontal", command=self.sql_tree.xview)
        self.sql_tree.configure(yscrollcommand=sql_y.set, xscrollcommand=sql_x.set)
        self.sql_tree.grid(row=0, column=0, sticky="nsew")
        sql_y.grid(row=0, column=1, sticky="ns")
        sql_x.grid(row=1, column=0, sticky="ew")

    def _build_character_subtab(self) -> None:
        tab = self.char_subtab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        top = ttk.Frame(tab)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 3))
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="Unit:").grid(row=0, column=0, sticky="w", padx=(0, 4))
        self.char_query_var = tk.StringVar(master=self.frame)
        self.char_query_entry = ttk.Entry(top, textvariable=self.char_query_var, width=16)
        self.char_query_entry.grid(row=0, column=1, sticky="ew", padx=(0, 4))
        self.char_query_entry.bind("<Return>", lambda _event: self._submit_character_lookup())

        self.btn_load_char = ttk.Button(
            top, text="Load", style="Primary.TButton", command=self._submit_character_lookup
        )
        self.btn_load_char.grid(row=0, column=2, padx=(0, 4))

        self.btn_prev_char = ttk.Button(
            top, text="\u2039", width=3, command=self._load_prev_character
        )
        self.btn_prev_char.grid(row=0, column=3, padx=(0, 2))

        self.btn_next_char = ttk.Button(
            top, text="\u203a", width=3, command=self._load_next_character
        )
        self.btn_next_char.grid(row=0, column=4, padx=(0, 6))

        self.btn_export_unit_jsonl = ttk.Button(
            top, text="Export JSONL...", command=self._export_unit_jsonl
        )
        self.btn_export_unit_jsonl.grid(row=0, column=5)

        self.char_paned = ttk.Panedwindow(tab, orient="horizontal")
        self.char_paned.grid(row=1, column=0, sticky="nsew")

        left_box = ttk.Frame(self.char_paned)
        left_box.columnconfigure(0, weight=1)
        left_box.rowconfigure(0, weight=1)
        self.char_detail_text = tk.Text(
            left_box,
            height=5,
            wrap="word",
            bg=self._colors["input_bg"],
            fg=self._colors["text"],
            insertbackground=self._colors["text"],
            relief="flat",
            font=_mono_font(),
            state="disabled",
        )
        char_y = ttk.Scrollbar(
            left_box, orient="vertical", command=self.char_detail_text.yview
        )
        self.char_detail_text.configure(yscrollcommand=char_y.set)
        self.char_detail_text.grid(row=0, column=0, sticky="nsew")
        char_y.grid(row=0, column=1, sticky="ns")
        _write_readonly_text(
            self.char_detail_text,
            "Enter a unit ID, name, or alias and click Load to inspect Basic Info, "
            "Profile, Skills, Stories, Comments, Room Comments, and Unique Equipment.",
        )

        right_box = ttk.Frame(self.char_paned, width=180)
        right_box.columnconfigure(0, weight=1)
        right_box.rowconfigure(1, weight=1)
        ttk.Label(right_box, text="Related Tables (double-click)", style="Muted.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 2)
        )
        self.related_tables_tree = ttk.Treeview(
            right_box,
            columns=("table", "count"),
            show="headings",
            selectmode="browse",
            height=5,
        )
        self.related_tables_tree.heading("table", text="Table")
        self.related_tables_tree.heading("count", text="Rows")
        self.related_tables_tree.column("table", width=115, minwidth=80, anchor="w", stretch=True)
        self.related_tables_tree.column("count", width=48, minwidth=40, anchor="e", stretch=False)
        rel_y = ttk.Scrollbar(
            right_box, orient="vertical", command=self.related_tables_tree.yview
        )
        self.related_tables_tree.configure(yscrollcommand=rel_y.set)
        self.related_tables_tree.grid(row=1, column=0, sticky="nsew")
        rel_y.grid(row=1, column=1, sticky="ns")
        self.related_tables_tree.bind("<Double-1>", self._on_related_table_double_click)

        self.char_paned.add(left_box, weight=3)
        self.char_paned.add(right_box, weight=1)

    def _attach_tooltips(self) -> None:
        self._add_tooltip(
            self.btn_refresh_db,
            "Reload the table list and row counts from the active read-only Master DB.",
        )
        self._add_tooltip(
            self.btn_quick_find,
            "Open Quick Find (Ctrl+K) to jump directly to any database table.",
        )
        self._add_tooltip(
            self.btn_global_search,
            "Search all non-empty tables for matching text or numeric IDs.",
        )
        self._add_tooltip(
            self.table_filter_entry,
            "Filter the sidebar table list by table name (pure in-memory filter).",
        )
        self._add_tooltip(
            self.col_filter_entry,
            "Column filters separated by ';', e.g. unit_id=103601; rarity>=3; comment!=null.",
        )
        self._add_tooltip(
            self.btn_apply_table_filter,
            "Apply the row search and column filters to the selected table.",
        )
        self._add_tooltip(
            self.hide_empty_check,
            "Hide columns whose cells on the current page are all empty or 0. "
            "Full row details remain visible below.",
        )
        self._add_tooltip(
            self.btn_schema,
            "Inspect columns, primary keys, indexes, and CREATE TABLE SQL for the selected table.",
        )
        self._add_tooltip(
            self.btn_follow_value,
            "Find other tables containing the same column value from the selected row.",
        )
        self._add_tooltip(
            self.btn_export_table_csv,
            "Stream all filtered rows across all pages to a formula-safe UTF-8 BOM CSV file.",
        )
        self._add_tooltip(
            self.btn_run_sql,
            "Execute one strictly read-only SELECT/PRAGMA statement (Ctrl+Enter).",
        )
        self._add_tooltip(
            self.btn_export_sql_csv,
            "Export the current SQL Console result rows to a formula-safe UTF-8 BOM CSV file.",
        )
        self._add_tooltip(
            self.btn_load_char,
            "Load all schema-available data for a unit by ID, name, or alias.",
        )
        self._add_tooltip(
            self.btn_prev_char,
            "Load the previous unit in unit_data.",
        )
        self._add_tooltip(
            self.btn_next_char,
            "Load the next unit in unit_data.",
        )
        self._add_tooltip(
            self.btn_export_unit_jsonl,
            "Export this unit's aggregated records to JSONL when available.",
        )

    def _sync_controls(self) -> None:
        if self._disposed:
            return
        avail = self._db_available
        has_table = avail and bool(self._selected_table)
        has_rows = has_table and bool(self._full_rows)
        has_sql_rows = avail and bool(self._last_sql_columns)

        normal_if_avail = "normal" if avail else "disabled"
        readonly_if_avail = "readonly" if avail else "disabled"

        for widget in (
            self.btn_refresh_db,
            self.btn_quick_find,
            self.global_search_entry,
            self.btn_global_search,
            self.table_filter_entry,
            self.row_search_entry,
            self.col_filter_entry,
            self.hide_empty_check,
            self.btn_run_sql,
            self.char_query_entry,
            self.btn_load_char,
        ):
            try:
                widget.configure(state=normal_if_avail)
            except tk.TclError:
                pass

        for combo in (self.page_size_combo, self.sql_history_combo):
            try:
                combo.configure(state=readonly_if_avail)
            except tk.TclError:
                pass

        try:
            self.sql_text.configure(state=normal_if_avail)
        except tk.TclError:
            pass

        self._set_button_state(self.btn_apply_table_filter, has_table)
        self._set_button_state(self.btn_schema, has_table)
        self._set_button_state(self.btn_follow_value, has_rows)
        self._set_button_state(self.btn_export_table_csv, has_table)
        self._set_button_state(
            self.btn_prev_page, has_table and self._page_count > 0 and self._current_page > 0
        )
        self._set_button_state(
            self.btn_next_page,
            has_table and self._page_count > 0 and (self._current_page + 1) < self._page_count,
        )
        self._set_button_state(self.btn_export_sql_csv, has_sql_rows)
        self._set_button_state(self.btn_prev_char, avail and self._prev_unit_id is not None)
        self._set_button_state(self.btn_next_char, avail and self._next_unit_id is not None)
        self._set_button_state(
            self.btn_export_unit_jsonl,
            avail and self._current_unit_id is not None and self._on_export_unit_jsonl is not None,
        )

    @staticmethod
    def _set_button_state(button: ttk.Button, enabled: bool) -> None:
        try:
            button.configure(state="normal" if enabled else "disabled")
        except tk.TclError:
            pass

    def _notify_user_info(self, title: str, message: str) -> None:
        if self._notify_info is not None:
            self._notify_info(title, message)
            return
        try:
            messagebox.showinfo(title, message, parent=self.frame.winfo_toplevel())
        except tk.TclError:
            pass

    def _notify_user_error(self, title: str, message: str) -> None:
        if self._notify_error is not None:
            self._notify_error(title, message)
            return
        try:
            messagebox.showerror(title, message, parent=self.frame.winfo_toplevel())
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Public state updates from application layer
    # ------------------------------------------------------------------
    def set_db_available(self, available: bool) -> None:
        if self._disposed:
            return
        self._db_available = bool(available)
        if not self._db_available:
            self.close_aux_windows()
            self._tables = ()
            self._selected_table = None
            self._current_page = 0
            self._page_count = 0
            self._total_rows = 0
            self._sort_column = None
            self._sort_desc = False
            self._all_columns = ()
            self._visible_columns = ()
            self._full_rows = ()
            self._last_sql_columns = ()
            self._last_sql_rows = ()
            self._current_unit_id = None
            self._prev_unit_id = None
            self._next_unit_id = None
            self._populate_table_sidebar()
            self._clear_tree(self.data_tree, cancel_kind="data")
            self._clear_tree(self.sql_tree, cancel_kind="sql")
            self._clear_tree(self.related_tables_tree, cancel_kind=None)
            self.db_summary_var.set(
                "Master DB is not installed. Click the Master DB header indicator to install a validated copy."
            )
            self.page_info_var.set("Master DB missing")
            _write_readonly_text(
                self.row_detail_text,
                "Master DB is not installed.",
            )
            _write_readonly_text(
                self.char_detail_text,
                "Master DB is not installed.",
            )
        else:
            if not self._tables:
                self.db_summary_var.set("Master DB ready — click Refresh or select DB Browser to load tables.")
        self._sync_controls()

    def set_overview(self, overview: Any) -> None:
        if self._disposed:
            return
        tables = tuple(
            (str(t.name), int(t.row_count), int(t.column_count))
            for t in getattr(overview, "tables", ())
        )
        self._tables = tables
        db_name = getattr(getattr(overview, "db_path", None), "name", "") or str(
            getattr(overview, "db_path", "master.db")
        )
        size_text = _format_size(int(getattr(overview, "size_bytes", 0)))
        table_count = int(getattr(overview, "table_count", len(tables)))
        total_rows = int(getattr(overview, "total_rows", 0))
        empty_tables = int(getattr(overview, "empty_tables", 0))
        self.db_summary_var.set(
            f"{db_name} ({size_text}) · {table_count:,} tables ({empty_tables:,} empty) · {total_rows:,} rows"
        )
        if self._selected_table and not any(name == self._selected_table for name, _, _ in tables):
            self._selected_table = None
        self._populate_table_sidebar()
        self._sync_controls()

    def set_table_page(self, result: Any) -> None:
        if self._disposed:
            return
        self._selected_table = str(result.table_name)
        self._all_columns = tuple(str(c) for c in result.columns)
        self._visible_columns = tuple(str(c) for c in result.visible_columns)
        self._full_rows = tuple(tuple(str(v) for v in row) for row in result.full_rows)
        self._current_page = int(result.page)
        self._page_count = int(result.page_count)
        self._total_rows = int(result.total_rows)
        hidden = int(getattr(result, "hidden_empty_columns", 0))

        if self._total_rows == 0:
            self.page_info_var.set(f"{self._selected_table}: 0 rows")
        else:
            suffix = f" ({hidden} hidden)" if hidden > 0 else ""
            self.page_info_var.set(
                f"Page {self._current_page + 1}/{self._page_count} · {self._total_rows:,} rows{suffix}"
            )

        self._select_sidebar_table_silently(self._selected_table)
        self._render_data_grid(self._visible_columns, tuple(result.rows))
        if self._full_rows:
            self._display_row_detail(0)
        else:
            _write_readonly_text(self.row_detail_text, f"{self._selected_table}: no matching rows.")
        self._sync_controls()

    def set_sql_result(self, result: Any, *, executed_sql: str = "") -> None:
        if self._disposed:
            return
        columns = tuple(str(c) for c in result.columns)
        rows = tuple(tuple(str(v) for v in row) for row in result.rows)
        row_count = int(result.row_count)
        truncated = bool(result.truncated)
        elapsed_ms = float(result.elapsed_ms)

        self._last_sql_columns = columns
        self._last_sql_rows = rows
        if executed_sql.strip():
            self._record_sql_history(executed_sql.strip())

        trunc_note = " (truncated)" if truncated else ""
        self.sql_status_var.set(f"{row_count:,} rows{trunc_note} in {elapsed_ms:.1f} ms")
        self._render_sql_grid(columns, rows)
        self._sync_controls()

    def set_sql_error(self, message: str) -> None:
        if self._disposed:
            return
        self.sql_status_var.set(f"Error: {message}")
        self._sync_controls()

    def set_character_map(self, result: Any) -> None:
        if self._disposed:
            return
        self._current_unit_id = int(result.unit_id)
        self._prev_unit_id = getattr(result, "prev_unit_id", None)
        self._next_unit_id = getattr(result, "next_unit_id", None)

        lines: list[str] = []
        header = f"Unit {result.unit_id} — {result.unit_name}"
        if result.unit_name_jp and result.unit_name_jp != result.unit_name:
            header += f" ({result.unit_name_jp})"
        lines.append(header)
        lines.append("=" * min(72, max(24, len(header))))

        warnings = getattr(result, "warnings", ()) or ()
        if warnings:
            lines.append("")
            for warning in warnings:
                lines.append(f"[Note] {warning}")

        for section in getattr(result, "sections", ()) or ():
            lines.append("")
            lines.append(f"[{section.title}]  ({section.source_table} · {len(section.rows)} row(s))")
            cols = tuple(section.columns)
            for idx, row in enumerate(section.rows, start=1):
                if len(section.rows) > 1:
                    lines.append(f"  -- Record #{idx} --")
                for col, val in zip(cols, row):
                    if val != "":
                        lines.append(f"  {col}: {val}")

        _write_readonly_text(self.char_detail_text, "\n".join(lines))

        self._clear_tree(self.related_tables_tree, cancel_kind=None)
        for hit in getattr(result, "related_tables", ()) or ():
            self.related_tables_tree.insert(
                "",
                "end",
                values=(str(hit.table_name), f"{int(hit.match_count):,}"),
            )
        self.workspace_notebook.select(self.char_subtab)
        self._sync_controls()

    def set_status_error(self, message: str) -> None:
        if self._disposed:
            return
        self.page_info_var.set(f"Error: {message[:80]}")
        self._sync_controls()

    # ------------------------------------------------------------------
    # Sidebar filtering & table selection
    # ------------------------------------------------------------------
    def _schedule_table_filter(self, *_: str) -> None:
        if self._disposed:
            return
        if self._table_filter_after_id is not None:
            try:
                self.frame.after_cancel(self._table_filter_after_id)
            except tk.TclError:
                pass
            self._table_filter_after_id = None
        self._table_filter_after_id = self.frame.after(100, self._populate_table_sidebar)

    def _populate_table_sidebar(self) -> None:
        self._table_filter_after_id = None
        if self._disposed:
            return
        needle = self.table_filter_var.get().strip().casefold()
        self._suppress_table_select = True
        try:
            existing = self.table_tree.get_children()
            if existing:
                self.table_tree.delete(*existing)
            matched_selected = False
            for name, row_count, _col_count in self._tables:
                if needle and needle not in name.casefold():
                    continue
                self.table_tree.insert("", "end", iid=name, values=(name, f"{row_count:,}"))
                if name == self._selected_table:
                    matched_selected = True
            if matched_selected and self._selected_table:
                self.table_tree.selection_set(self._selected_table)
                self.table_tree.focus(self._selected_table)
        finally:
            self._suppress_table_select = False

    def _select_sidebar_table_silently(self, table_name: str) -> None:
        self._suppress_table_select = True
        try:
            if self.table_tree.exists(table_name):
                self.table_tree.selection_set(table_name)
                self.table_tree.focus(table_name)
                self.table_tree.see(table_name)
        except tk.TclError:
            pass
        finally:
            self._suppress_table_select = False

    def _on_table_tree_select(self, _event: Any = None) -> None:
        if self._disposed or self._suppress_table_select or not self._db_available:
            return
        selected = self.table_tree.selection()
        if not selected:
            return
        table_name = str(selected[0])
        if table_name == self._selected_table and self._all_columns:
            return
        self._open_table(table_name, reset_filters=True)

    def _on_column_filter_edit(self, *_args: Any) -> None:
        if not self._suppress_col_filter_edit:
            self._exact_column_filter = None

    def _open_table(
        self,
        table_name: str,
        *,
        reset_filters: bool = False,
        search: str | None = None,
        column_filter: str | None = None,
        exact_column_filter: tuple[str, str] | None = None,
    ) -> None:
        if self._disposed or not self._db_available:
            return
        self._selected_table = table_name
        self._current_page = 0
        self._sort_column = None
        self._sort_desc = False
        if reset_filters:
            self.row_search_var.set("")
            self.col_filter_var.set("")
        if search is not None:
            self.row_search_var.set(search)
        if column_filter is not None:
            self.col_filter_var.set(column_filter)
        if exact_column_filter is not None:
            self._exact_column_filter = exact_column_filter
            column, value = exact_column_filter
            self._suppress_col_filter_edit = True
            try:
                self.col_filter_var.set(f"{column}={value!r}")
            finally:
                self._suppress_col_filter_edit = False
        self.workspace_notebook.select(self.table_subtab)
        self._select_sidebar_table_silently(table_name)
        self._dispatch_table_query(page=0)

    def _current_page_size(self) -> int:
        try:
            value = int(self.page_size_var.get())
        except (TypeError, ValueError):
            value = DEFAULT_PAGE_SIZE
        return max(1, min(1000, value))

    def _dispatch_table_query(self, *, page: int | None = None) -> None:
        if self._disposed or not self._db_available or not self._selected_table:
            return
        target_page = self._current_page if page is None else max(0, int(page))
        request = DbTableQueryRequest(
            table_name=self._selected_table,
            page=target_page,
            page_size=self._current_page_size(),
            search=self.row_search_var.get().strip(),
            column_filter_text=(
                "" if self._exact_column_filter is not None else self.col_filter_var.get().strip()
            ),
            exact_column_filter=self._exact_column_filter,
            sort_column=self._sort_column,
            sort_desc=self._sort_desc,
            hide_empty_cols=bool(self.hide_empty_var.get()),
        )
        self._on_query_table(request)

    def _apply_table_filters(self) -> None:
        self._dispatch_table_query(page=0)

    def _on_hide_empty_toggled(self) -> None:
        if self._selected_table:
            self._dispatch_table_query(page=self._current_page)

    def _on_page_size_changed(self) -> None:
        if self._selected_table:
            self._dispatch_table_query(page=0)

    def _prev_page(self) -> None:
        if self._current_page > 0:
            self._dispatch_table_query(page=self._current_page - 1)

    def _next_page(self) -> None:
        if self._page_count > 0 and (self._current_page + 1) < self._page_count:
            self._dispatch_table_query(page=self._current_page + 1)

    def _toggle_sort(self, column_name: str) -> None:
        if self._disposed or not self._db_available or not self._selected_table:
            return
        if self._sort_column == column_name:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_column = column_name
            self._sort_desc = False
        self._dispatch_table_query(page=0)

    def _on_data_row_selected(self, _event: Any = None) -> None:
        if self._disposed:
            return
        selected = self.data_tree.selection()
        if not selected:
            return
        try:
            idx = int(selected[0])
        except (TypeError, ValueError):
            return
        self._display_row_detail(idx)

    def _display_row_detail(self, index: int) -> None:
        if index < 0 or index >= len(self._full_rows):
            return
        row = self._full_rows[index]
        lines = [f"{col}: {val}" for col, val in zip(self._all_columns, row)]
        _write_readonly_text(self.row_detail_text, "\n".join(lines))

    # ------------------------------------------------------------------
    # Batched Treeview rendering
    # ------------------------------------------------------------------
    def _clear_tree(self, tree: ttk.Treeview, *, cancel_kind: str | None) -> None:
        if cancel_kind == "data":
            self._cancel_data_render()
        elif cancel_kind == "sql":
            self._cancel_sql_render()
        try:
            existing = tree.get_children()
            if existing:
                tree.delete(*existing)
        except tk.TclError:
            pass

    def _cancel_data_render(self) -> None:
        self._data_render_gen += 1
        if self._data_render_after_id is not None:
            try:
                self.frame.after_cancel(self._data_render_after_id)
            except tk.TclError:
                pass
            self._data_render_after_id = None

    def _cancel_sql_render(self) -> None:
        self._sql_render_gen += 1
        if self._sql_render_after_id is not None:
            try:
                self.frame.after_cancel(self._sql_render_after_id)
            except tk.TclError:
                pass
            self._sql_render_after_id = None

    def _render_data_grid(
        self,
        columns: tuple[str, ...],
        rows: tuple[tuple[str, ...], ...],
    ) -> None:
        self._clear_tree(self.data_tree, cancel_kind="data")
        col_ids = tuple(f"c{i}" for i in range(len(columns)))
        self.data_tree.configure(columns=col_ids)
        for cid, col_name in zip(col_ids, columns):
            arrow = ""
            if col_name == self._sort_column:
                arrow = " \u25bc" if self._sort_desc else " \u25b2"
            self.data_tree.heading(
                cid,
                text=f"{col_name}{arrow}",
                command=lambda name=col_name: self._toggle_sort(name),
            )
            width = max(70, min(220, len(col_name) * 9 + 24))
            self.data_tree.column(cid, width=width, minwidth=50, anchor="w", stretch=False)

        generation = self._data_render_gen
        bounded = rows[:_MAX_TREE_ROWS]

        def _insert_batch(offset: int = 0) -> None:
            if self._disposed or generation != self._data_render_gen:
                return
            self._data_render_after_id = None
            end = min(offset + _BATCH_SIZE, len(bounded))
            for idx in range(offset, end):
                self.data_tree.insert("", "end", iid=str(idx), values=bounded[idx])
            if end < len(bounded):
                self._data_render_after_id = self.frame.after(1, _insert_batch, end)
            elif bounded and not self.data_tree.selection():
                try:
                    self.data_tree.selection_set("0")
                    self.data_tree.focus("0")
                except tk.TclError:
                    pass

        _insert_batch(0)

    def _render_sql_grid(
        self,
        columns: tuple[str, ...],
        rows: tuple[tuple[str, ...], ...],
    ) -> None:
        self._clear_tree(self.sql_tree, cancel_kind="sql")
        col_ids = tuple(f"s{i}" for i in range(len(columns)))
        self.sql_tree.configure(columns=col_ids)
        for cid, col_name in zip(col_ids, columns):
            self.sql_tree.heading(cid, text=col_name)
            width = max(70, min(240, len(col_name) * 9 + 24))
            self.sql_tree.column(cid, width=width, minwidth=50, anchor="w", stretch=False)

        generation = self._sql_render_gen
        bounded = rows[:_MAX_TREE_ROWS]

        def _insert_batch(offset: int = 0) -> None:
            if self._disposed or generation != self._sql_render_gen:
                return
            self._sql_render_after_id = None
            end = min(offset + _BATCH_SIZE, len(bounded))
            for idx in range(offset, end):
                self.sql_tree.insert("", "end", values=bounded[idx])
            if end < len(bounded):
                self._sql_render_after_id = self.frame.after(1, _insert_batch, end)

        _insert_batch(0)

    # ------------------------------------------------------------------
    # SQL Console & Character Map actions
    # ------------------------------------------------------------------
    def _handle_refresh_click(self) -> None:
        if self._disposed or not self._db_available:
            return
        self.close_aux_windows()
        self._on_refresh_overview()

    def _on_sql_ctrl_return(self, _event: Any = None) -> str:
        self._submit_sql()
        return "break"

    def _submit_sql(self) -> None:
        if self._disposed or not self._db_available:
            return
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql:
            self.sql_status_var.set("Enter a read-only SQL query.")
            return
        self.close_aux_windows()
        self._on_run_sql(DbSqlRequest(sql=sql))

    def _record_sql_history(self, sql: str) -> None:
        compact = " ".join(sql.split())
        if not compact:
            return
        self._sql_history = [item for item in self._sql_history if item != sql]
        self._sql_history.insert(0, sql)
        del self._sql_history[MAX_SQL_HISTORY:]
        labels = [
            (line[:60] + "\u2026") if len(line) > 60 else line
            for line in (" ".join(item.split()) for item in self._sql_history)
        ]
        self.sql_history_combo.configure(values=labels)
        if labels:
            self.sql_history_var.set(labels[0])

    def _on_sql_history_selected(self, _event: Any = None) -> None:
        if self._disposed:
            return
        idx = self.sql_history_combo.current()
        if 0 <= idx < len(self._sql_history):
            self.sql_text.delete("1.0", "end")
            self.sql_text.insert("1.0", self._sql_history[idx])

    def _submit_character_lookup(self) -> None:
        if self._disposed or not self._db_available:
            return
        query = self.char_query_var.get().strip()
        if not query:
            self._notify_user_info("Character Map", "Enter a unit ID, name, or alias first.")
            return
        self.close_aux_windows()
        self._on_load_character(DbCharacterMapRequest(query=query))

    def _load_prev_character(self) -> None:
        if self._disposed or not self._db_available or self._prev_unit_id is None:
            return
        self.char_query_var.set(str(self._prev_unit_id))
        self.close_aux_windows()
        self._on_load_character(DbCharacterMapRequest(query=str(self._prev_unit_id)))

    def _load_next_character(self) -> None:
        if self._disposed or not self._db_available or self._next_unit_id is None:
            return
        self.char_query_var.set(str(self._next_unit_id))
        self.close_aux_windows()
        self._on_load_character(DbCharacterMapRequest(query=str(self._next_unit_id)))

    def _export_unit_jsonl(self) -> None:
        if (
            self._disposed
            or not self._db_available
            or self._current_unit_id is None
            or self._on_export_unit_jsonl is None
        ):
            return
        self.close_aux_windows()
        self._on_export_unit_jsonl(self._current_unit_id)

    def _on_related_table_double_click(self, _event: Any = None) -> str | None:
        if self._disposed or not self._db_available or self._current_unit_id is None:
            return None
        selected = self.related_tables_tree.selection()
        if not selected:
            return None
        values = self.related_tables_tree.item(selected[0], "values")
        if not values:
            return None
        table_name = str(values[0])
        self._open_table(
            table_name,
            reset_filters=True,
            column_filter=f"unit_id={self._current_unit_id}",
        )
        return "break"

    # ------------------------------------------------------------------
    # CSV exports
    # ------------------------------------------------------------------
    def _export_table_csv(self) -> None:
        if self._disposed or not self._db_available or not self._selected_table:
            return
        self.close_aux_windows()
        dest = self._pick_save_file(
            parent=self.frame.winfo_toplevel(),
            title=f"Export {self._selected_table} to CSV",
            defaultextension=".csv",
            initialfile=f"{self._selected_table}.csv",
            filetypes=(("CSV Files", "*.csv"), ("All Files", "*.*")),
        )
        if not dest:
            return
        self._on_export_table_csv(
            DbTableExportRequest(
                table_name=self._selected_table,
                destination=str(dest),
                search=self.row_search_var.get().strip(),
                column_filter_text=(
                    "" if self._exact_column_filter is not None else self.col_filter_var.get().strip()
                ),
                exact_column_filter=self._exact_column_filter,
                sort_column=self._sort_column,
                sort_desc=self._sort_desc,
                visible_columns=None,
                overwrite=True,
            )
        )

    def _export_sql_csv(self) -> None:
        if self._disposed or not self._db_available or not self._last_sql_columns:
            return
        self.close_aux_windows()
        dest = self._pick_save_file(
            parent=self.frame.winfo_toplevel(),
            title="Export SQL Results to CSV",
            defaultextension=".csv",
            initialfile="sql_query_results.csv",
            filetypes=(("CSV Files", "*.csv"), ("All Files", "*.*")),
        )
        if not dest:
            return
        self._on_export_sql_csv(
            DbSqlExportRequest(
                destination=str(dest),
                columns=self._last_sql_columns,
                rows=self._last_sql_rows,
                overwrite=True,
            )
        )

    # ------------------------------------------------------------------
    # Auxiliary popups (Quick Find, Global Search, Follow Value, Schema)
    # ------------------------------------------------------------------
    def _create_aux_window(self, key: str, title: str, geometry: str) -> tk.Toplevel:
        self._close_aux_window(key)
        top = self.frame.winfo_toplevel()
        win = tk.Toplevel(top)
        win.title(title)
        win.transient(top)
        win.geometry(geometry)
        win.columnconfigure(0, weight=1)
        win.rowconfigure(1, weight=1)

        def _close(_event: Any = None) -> None:
            self._close_aux_window(key)

        def _on_destroy(event: Any) -> None:
            if getattr(event, "widget", None) is win and self._aux_windows.get(key) is win:
                self._aux_windows.pop(key, None)
                self._detach_aux_traces(key)

        win.protocol("WM_DELETE_WINDOW", _close)
        win.bind("<Escape>", _close)
        win.bind("<Destroy>", _on_destroy, add="+")
        self._aux_windows[key] = win
        return win

    def _detach_aux_traces(self, key: str) -> None:
        for variable, token in self._aux_traces.pop(key, ()):
            try:
                variable.trace_remove("write", token)
            except tk.TclError:
                pass

    def _close_aux_window(self, key: str) -> None:
        self._detach_aux_traces(key)
        win = self._aux_windows.pop(key, None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass

    def close_aux_windows(self) -> None:
        """Close all transient DB Browser popups safely (also invoked by _set_busy)."""
        for key in list(self._aux_windows):
            self._close_aux_window(key)

    def open_quick_find(self) -> None:
        """Open the Ctrl+K Quick Find table jump popup."""
        if self._disposed or not self._db_available:
            return
        if not self._tables:
            self._notify_user_info(
                "Quick Find",
                "Table list is not loaded yet. Click Refresh first.",
            )
            return

        win = self._create_aux_window("quick_find", "Quick Find Table (Ctrl+K)", "420x360")
        query_var = tk.StringVar(master=win)
        entry = ttk.Entry(win, textvariable=query_var)
        entry.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8, pady=(8, 4))

        tree = ttk.Treeview(
            win, columns=("table", "rows"), show="headings", selectmode="browse", height=12
        )
        tree.heading("table", text="Table")
        tree.heading("rows", text="Rows")
        tree.column("table", width=280, anchor="w", stretch=True)
        tree.column("rows", width=90, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 8))
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 8), pady=(0, 8))

        def _refresh(*_: Any) -> None:
            if not win.winfo_exists():
                return
            needle = query_var.get().strip().casefold()
            existing = tree.get_children()
            if existing:
                tree.delete(*existing)
            first_id: str | None = None
            for name, row_count, _col_count in self._tables:
                if needle and needle not in name.casefold():
                    continue
                tree.insert("", "end", iid=name, values=(name, f"{row_count:,}"))
                if first_id is None:
                    first_id = name
            if first_id is not None:
                tree.selection_set(first_id)
                tree.focus(first_id)

        def _choose(_event: Any = None) -> str:
            selected = tree.selection()
            if not selected:
                children = tree.get_children()
                if not children:
                    return "break"
                target = str(children[0])
            else:
                target = str(selected[0])
            self._close_aux_window("quick_find")
            self._open_table(target, reset_filters=True)
            return "break"

        token = query_var.trace_add("write", _refresh)
        self._aux_traces["quick_find"] = [(query_var, token)]
        entry.bind("<Return>", _choose)
        tree.bind("<Double-1>", _choose)
        tree.bind("<Return>", _choose)
        _refresh()
        entry.focus_set()

    def _submit_global_search(self) -> None:
        if self._disposed or not self._db_available:
            return
        query = self.global_search_var.get().strip()
        if not query:
            self._notify_user_info("Search All Tables", "Enter text or an ID to search across tables.")
            return
        self.close_aux_windows()
        self._on_global_search(query)

    def show_global_search_popup(self, query: str, hits: Sequence[Any]) -> None:
        if self._disposed:
            return
        if not hits:
            self._notify_user_info("Search All Tables", f"No matching tables found for {query!r}.")
            return
        win = self._create_aux_window(
            "global_search", f"Global Search: {query}", "460x360"
        )
        ttk.Label(
            win,
            text=f"{len(hits)} table(s) matched {query!r}. Double-click a table to open filtered rows.",
            style="Muted.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 4))

        tree = ttk.Treeview(
            win, columns=("table", "matches"), show="headings", selectmode="browse", height=12
        )
        tree.heading("table", text="Table")
        tree.heading("matches", text="Matches")
        tree.column("table", width=310, anchor="w", stretch=True)
        tree.column("matches", width=100, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 8))
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 8), pady=(0, 8))

        for hit in hits:
            tree.insert(
                "",
                "end",
                values=(str(hit.table_name), f"{int(hit.match_count):,}"),
            )

        def _open_hit(_event: Any = None) -> str:
            selected = tree.selection()
            if not selected:
                return "break"
            vals = tree.item(selected[0], "values")
            if not vals:
                return "break"
            target_table = str(vals[0])
            self._close_aux_window("global_search")
            self._open_table(target_table, reset_filters=True, search=query)
            return "break"

        tree.bind("<Double-1>", _open_hit)
        tree.bind("<Return>", _open_hit)

    def _request_schema(self) -> None:
        if self._disposed or not self._db_available or not self._selected_table:
            return
        self.close_aux_windows()
        self._on_load_schema(self._selected_table)

    def show_schema_popup(self, schema: Any) -> None:
        if self._disposed:
            return
        table_name = str(schema.table_name)
        win = self._create_aux_window("schema", f"Schema: {table_name}", "620x440")
        win.rowconfigure(0, weight=0)
        win.rowconfigure(1, weight=1)
        ttk.Label(
            win,
            text=f"Table {table_name} ({len(schema.columns)} column(s), {len(schema.indexes)} index(es))",
            style="Section.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 4))

        text = tk.Text(
            win,
            wrap="word",
            bg=self._colors["input_bg"],
            fg=self._colors["text"],
            relief="flat",
            font=_mono_font(),
            state="disabled",
        )
        scroll = ttk.Scrollbar(win, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 8))
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 8), pady=(0, 8))

        lines: list[str] = ["Columns:"]
        for col in schema.columns:
            flags: list[str] = []
            if col.pk:
                flags.append(f"PK#{col.pk}")
            if col.notnull:
                flags.append("NOT NULL")
            if col.default_value is not None:
                flags.append(f"DEFAULT {col.default_value}")
            flag_text = f"  [{', '.join(flags)}]" if flags else ""
            lines.append(f"  {col.cid:>2}. {col.name} ({col.col_type or 'ANY'}){flag_text}")
        if schema.indexes:
            lines.append("")
            lines.append("Indexes:")
            for idx_name in schema.indexes:
                lines.append(f"  - {idx_name}")
        if schema.create_sql:
            lines.append("")
            lines.append("CREATE TABLE SQL:")
            lines.append(str(schema.create_sql))
        _write_readonly_text(text, "\n".join(lines))

    def _open_follow_value_picker(self) -> None:
        if self._disposed or not self._db_available or not self._selected_table or not self._full_rows:
            return
        selected = self.data_tree.selection()
        row_idx = 0
        if selected:
            try:
                row_idx = int(selected[0])
            except (TypeError, ValueError):
                row_idx = 0
        if row_idx < 0 or row_idx >= len(self._full_rows):
            return

        row = self._full_rows[row_idx]
        candidates: list[tuple[str, str]] = []
        for col, val in zip(self._all_columns, row):
            clean = val.strip()
            if not clean or clean.startswith("<BLOB "):
                continue
            candidates.append((col, val))
        if not candidates:
            self._notify_user_info("Follow Value", "Selected row has no non-empty values to follow.")
            return

        # Prioritize *_id / id columns first for quick cross-table navigation.
        candidates.sort(
            key=lambda pair: (
                0 if (pair[0].casefold() == "id" or pair[0].casefold().endswith("_id")) else 1,
                pair[0].casefold(),
            )
        )

        win = self._create_aux_window(
            "follow_picker", f"Follow Value from {self._selected_table}", "480x340"
        )
        ttk.Label(
            win,
            text="Select a column value to locate references in other tables:",
            style="Muted.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 4))

        tree = ttk.Treeview(
            win, columns=("column", "value"), show="headings", selectmode="browse", height=10
        )
        tree.heading("column", text="Column")
        tree.heading("value", text="Value")
        tree.column("column", width=180, anchor="w", stretch=False)
        tree.column("value", width=260, anchor="w", stretch=True)
        scroll = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 8))
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 8), pady=(0, 8))

        for idx, (col, val) in enumerate(candidates):
            preview = val if len(val) <= 120 else val[:119] + "\u2026"
            tree.insert("", "end", iid=str(idx), values=(col, preview))
        tree.selection_set("0")
        tree.focus("0")

        def _dispatch(_event: Any = None) -> str:
            sel = tree.selection()
            if not sel:
                return "break"
            col_name, full_val = candidates[int(sel[0])]
            exclude = self._selected_table
            self._close_aux_window("follow_picker")
            self._on_find_references(col_name, full_val, exclude)
            return "break"

        tree.bind("<Double-1>", _dispatch)
        tree.bind("<Return>", _dispatch)
        btn_row = ttk.Frame(win)
        btn_row.grid(row=2, column=0, columnspan=2, sticky="e", padx=8, pady=(0, 8))
        ttk.Button(btn_row, text="Find References", style="Primary.TButton", command=_dispatch).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(
            btn_row, text="Cancel", command=lambda: self._close_aux_window("follow_picker")
        ).pack(side="left")

    def show_value_references_popup(
        self,
        column_name: str,
        value: str,
        hits: Sequence[Any],
    ) -> None:
        if self._disposed:
            return
        if not hits:
            self._notify_user_info(
                "Follow Value",
                f"No other tables reference {column_name} = {value}.",
            )
            return
        win = self._create_aux_window(
            "follow_results", f"References: {column_name} = {value}", "480x360"
        )
        ttk.Label(
            win,
            text=f"{len(hits)} table(s) reference {column_name} = {value}. Double-click to open.",
            style="Muted.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 4))

        tree = ttk.Treeview(
            win, columns=("table", "column", "matches"), show="headings", selectmode="browse", height=12
        )
        tree.heading("table", text="Table")
        tree.heading("column", text="Column")
        tree.heading("matches", text="Rows")
        tree.column("table", width=220, anchor="w", stretch=True)
        tree.column("column", width=130, anchor="w", stretch=False)
        tree.column("matches", width=80, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=1, column=0, sticky="nsew", padx=(8, 0), pady=(0, 8))
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 8), pady=(0, 8))

        for hit in hits:
            tree.insert(
                "",
                "end",
                values=(str(hit.table_name), str(hit.column_name), f"{int(hit.match_count):,}"),
            )

        def _jump(_event: Any = None) -> str:
            sel = tree.selection()
            if not sel:
                return "break"
            vals = tree.item(sel[0], "values")
            if len(vals) < 2:
                return "break"
            target_table, target_col = str(vals[0]), str(vals[1])
            self._close_aux_window("follow_results")
            self._open_table(
                target_table,
                reset_filters=True,
                exact_column_filter=(target_col, value),
            )
            return "break"

        tree.bind("<Double-1>", _jump)
        tree.bind("<Return>", _jump)

    # ------------------------------------------------------------------
    # Lifecycle & A-17 disposal
    # ------------------------------------------------------------------
    def _on_destroy(self, event: Any) -> None:
        if getattr(event, "widget", None) is self.frame:
            self.dispose()

    def dispose(self) -> None:
        """Cancel timers, detach variable traces, close aux popups, and drop cached rows."""
        if self._disposed:
            return
        self._disposed = True

        if self._table_filter_after_id is not None:
            try:
                self.frame.after_cancel(self._table_filter_after_id)
            except tk.TclError:
                pass
            self._table_filter_after_id = None
        self._cancel_data_render()
        self._cancel_sql_render()

        for var, token in self._trace_bindings:
            try:
                var.trace_remove("write", token)
            except (tk.TclError, ValueError):
                pass
        self._trace_bindings.clear()

        self.close_aux_windows()

        for tip in self._tooltips:
            with suppress(tk.TclError):
                tip._hide()
        self._tooltips.clear()

        self._tables = ()
        self._all_columns = ()
        self._visible_columns = ()
        self._full_rows = ()
        self._last_sql_columns = ()
        self._last_sql_rows = ()
        self._sql_history.clear()


__all__ = [
    "DEFAULT_PAGE_SIZE",
    "MAX_SQL_HISTORY",
    "PAGE_SIZE_CHOICES",
    "DbBrowserTab",
    "DbCharacterMapRequest",
    "DbSqlExportRequest",
    "DbSqlRequest",
    "DbTableExportRequest",
    "DbTableQueryRequest",
]
