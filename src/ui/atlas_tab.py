"""Converter's Atlas view. The application owns all atlas processing and worker dispatch."""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .palette import COLORS
from .scroll_helper import attach_subtree_mousewheel

ATLAS_METADATA_FILETYPES = (
    ("Atlas Metadata", "*.atlas.json *.json *.atlas *.atlas.txt"),
    ("NGUI JSON", "*.atlas.json *.json"),
    ("Spine Atlas", "*.atlas *.atlas.txt"),
    ("All Files", "*.*"),
)
ATLAS_PAGE_FILETYPES = (("PNG Image", "*.png"), ("All Files", "*.*"))
ATLAS_MODES = ("Slice", "Compare", "Rebuild")
ATLAS_STATUS_FILTERS = ("All", "Changed / Issues", "Unchanged", "Omitted / Missing")

_RESTORE_TIP = (
    "Inspection only: expands sprites onto padded/original transparent canvases. "
    "Restored folders are rejected by Tight Rebuild."
)
_PAGE_TIP = (
    "Optional single-page PNG override (for renamed NGUI or single-page Spine PNGs). "
    "Leave blank for auto-detection or multi-page Spine atlases."
)
_SPRITES_TIP = (
    "Select a folder containing tight upright replacement PNGs. Partial folders "
    "(even 1 edited sprite) are supported; omitted sprites preserve original pixels."
)
_OUTPUT_TIP = (
    "Must point to a new directory that does not exist yet. "
    "Source metadata and PNG pages are never modified."
)
_HINTS = {
    "slice": "Extract upright PNGs into a new folder.",
    "compare": "Compare with another atlas or a folder of tight PNGs.",
    "rebuild": "Replace tight sprites on new copies of the pages.",
}
_BATCH_SIZE = 200
# A folder comparison can include both missing regions and unrelated extra PNGs.
_MAX_ROWS = 8192 + 16384
AtlasRow = tuple[str, str, str, str, str]


@dataclass(frozen=True)
class AtlasInspectRequest:
    metadata_path: str
    page_override: str | None = None


@dataclass(frozen=True)
class AtlasOperationRequest:
    operation: str
    metadata_path: str
    page_override: str | None = None
    restore_canvas: bool = False
    target_path: str | None = None
    target_page_override: str | None = None
    sprites_dir: str | None = None
    output_dir: str | None = None


def _is_folder(value: str) -> bool:
    try:
        return bool(value) and Path(value).expanduser().is_dir()
    except (OSError, RuntimeError, ValueError):
        return False


def _status_bucket(status: str) -> str:
    if status in ("unchanged", "supplied_unchanged"):
        return "Unchanged"
    if status in ("omitted", "missing"):
        return "Omitted / Missing"
    if status in ("modified", "added", "removed", "wrong_size", "extra", "replaced"):
        return "Changed / Issues"
    return "All"


class _AtlasCanvas(tk.Canvas):
    """Release the helper's Tcl callbacks as well as its subtree bindtag."""

    def __init__(self, parent: tk.Misc, background: str) -> None:
        super().__init__(parent, bg=background, highlightthickness=0, bd=0, width=1, height=1)
        self._class_commands: dict[tuple[str, str], list[str]] = {}

    def bind_class(self, className, sequence=None, func=None, add=None):
        token = super().bind_class(className, sequence, func, add)
        if callable(func) and token:
            self._class_commands.setdefault((className, sequence), []).append(token)
        return token

    def unbind_class(self, className, sequence):
        super().unbind_class(className, sequence)
        # Tkinter registers class commands on the root. unbind_class only
        # clears the binding script, keeping the Python closure alive.
        for token in self._class_commands.pop((className, sequence), ()):
            self._root().deletecommand(token)


class AtlasTab:
    """Own the form, immutable request snapshots and bounded results table."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_submit: Callable[[AtlasOperationRequest], None],
        on_inspect: Callable[[AtlasInspectRequest], None],
        register_tooltip: Callable[[tk.Misc, str], None] | None = None,
        colors: Mapping[str, str] = COLORS,
        pick_open_file: Callable[..., str] | None = None,
        pick_directory: Callable[..., str] | None = None,
        notify_error: Callable[[str, str], None] | None = None,
    ) -> None:
        self._on_submit = on_submit
        self._on_inspect = on_inspect
        self._pick_open_file = pick_open_file
        self._pick_directory = pick_directory
        self._notify_error = notify_error
        self._disposed = False
        self._trace_bindings: list[tuple[tk.Variable, str]] = []
        self._layout_after_id: str | None = None
        self._filter_after_id: str | None = None
        self._render_after_id: str | None = None
        self._render_generation = 0
        self._all_rows: tuple[tuple[str, str, str, str, str, str], ...] = ()

        self.frame = ttk.Frame(parent, padding=(6, 4))
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(0, weight=1)
        self.metadata_var = tk.StringVar(master=self.frame)
        self.page_var = tk.StringVar(master=self.frame)
        self.mode_var = tk.StringVar(master=self.frame, value=ATLAS_MODES[0])
        self.slice_output_var = tk.StringVar(master=self.frame)
        self.restore_canvas_var = tk.BooleanVar(master=self.frame)
        self.compare_target_var = tk.StringVar(master=self.frame)
        self.compare_target_page_var = tk.StringVar(master=self.frame)
        self.rebuild_sprites_var = tk.StringVar(master=self.frame)
        self.rebuild_output_var = tk.StringVar(master=self.frame)
        self.filter_var = tk.StringVar(master=self.frame)
        self.status_filter_var = tk.StringVar(master=self.frame, value=ATLAS_STATUS_FILTERS[0])
        self.summary_var = tk.StringVar(master=self.frame, value="Inspect an atlas to list its sprites.")
        self.diagnostics_var = tk.StringVar(master=self.frame)
        self.run_status_var = tk.StringVar(master=self.frame, value="Ready — Source files are never modified.")

        self.canvas = _AtlasCanvas(self.frame, colors["bg"])
        self.scrollbar = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.content = ttk.Frame(self.canvas)
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(2, weight=1)
        self._content_window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")

        self._build_inputs(register_tooltip)
        self._build_results(colors)
        self.action_row = ttk.Frame(self.frame, style="Card.TFrame", padding=(6, 4))
        self.action_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.action_row.columnconfigure(0, weight=1)
        self.status_badge_label = ttk.Label(
            self.action_row, textvariable=self.run_status_var, style="Card.TLabel", width=1
        )
        self.status_badge_label.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.btn_run = ttk.Button(self.action_row, style="Primary.TButton", command=self.submit)
        self.btn_run.grid(row=0, column=1)

        self._watch(self.mode_var, self._show_mode)
        self._watch(self.compare_target_var, self._sync_target_page)
        self._watch(self.filter_var, self._schedule_filter)
        self._watch(self.status_filter_var, self._schedule_filter)
        self.scroll_controller = attach_subtree_mousewheel(self.canvas, self.content)
        self.canvas.bind("<Configure>", self._schedule_layout, add="+")
        self.content.bind("<Configure>", self._schedule_layout, add="+")
        self.frame.bind("<Destroy>", self._on_destroy, add="+")
        self._show_mode()

    def _build_inputs(self, register_tooltip: Callable[[tk.Misc, str], None] | None) -> None:
        inputs = ttk.LabelFrame(self.content, text="Inputs", padding=(6, 4))
        inputs.grid(row=0, column=0, sticky="ew")
        inputs.columnconfigure(1, weight=1)
        inputs.bind("<Configure>", self._schedule_layout, add="+")

        def path_row(
            parent: ttk.Frame | ttk.LabelFrame, row: int, label: str, var: tk.StringVar,
            button: str, command: Callable[[], None], tip: str = "",
        ) -> tuple[ttk.Entry, ttk.Button]:
            ttk.Label(parent, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 6))
            entry = ttk.Entry(parent, textvariable=var, width=1)
            entry.grid(row=row, column=1, sticky="ew")
            browse = ttk.Button(parent, text=button, command=command)
            browse.grid(row=row, column=2, sticky="ew", padx=(6, 0), pady=1)
            if tip and register_tooltip:
                register_tooltip(entry, tip)
                register_tooltip(browse, tip)
            return entry, browse

        def last_button(parent: tk.Misc, row: int, text: str, command: Callable[[], None]) -> ttk.Button:
            button = ttk.Button(parent, text=text, command=command)
            button.grid(row=row, column=3, sticky="ew", padx=(6, 0))
            return button

        self.metadata_entry, self.btn_metadata = path_row(
            inputs, 0, "Metadata:", self.metadata_var, "Browse...", lambda: self._open(self.metadata_var)
        )
        self.btn_inspect = last_button(inputs, 0, "Inspect", self.inspect)
        self.page_entry, self.btn_page = path_row(
            inputs, 1, "Page PNG (opt):", self.page_var, "Page...", lambda: self._open(self.page_var, page=True),
            _PAGE_TIP,
        )
        self.btn_clear_page = last_button(inputs, 1, "Clear", lambda: self.page_var.set(""))
        ttk.Label(inputs, text="Mode:", style="Card.TLabel").grid(row=2, column=0, sticky="w")
        mode_row = ttk.Frame(inputs, style="Card.TFrame")
        mode_row.grid(row=2, column=1, columnspan=3, sticky="ew", pady=3)
        mode_row.columnconfigure(1, weight=1)
        self.mode_combo = ttk.Combobox(
            mode_row, textvariable=self.mode_var, values=ATLAS_MODES, state="readonly", width=12
        )
        self.mode_combo.grid(row=0, column=0)
        self.mode_hint = ttk.Label(mode_row, style="Muted.TLabel", wraplength=440)
        self.mode_hint.grid(row=0, column=1, sticky="w", padx=(8, 0))

        self.slice_panel = ttk.Frame(inputs, style="Card.TFrame")
        self.compare_panel = ttk.Frame(inputs, style="Card.TFrame")
        self.rebuild_panel = ttk.Frame(inputs, style="Card.TFrame")
        self._panels = {"slice": self.slice_panel, "compare": self.compare_panel, "rebuild": self.rebuild_panel}
        for panel in self._panels.values():
            panel.columnconfigure(1, weight=1)
            panel.grid(row=3, column=0, columnspan=4, sticky="ew")

        self.slice_output_entry, self.btn_slice_output = path_row(
            self.slice_panel, 0, "Output (new):", self.slice_output_var, "Browse...",
            lambda: self._directory(self.slice_output_var, new=True), _OUTPUT_TIP,
        )
        self.restore_canvas_check = ttk.Checkbutton(
            self.slice_panel, text="Restore canvas for inspection (cannot be used for Rebuild)",
            variable=self.restore_canvas_var,
        )
        self.restore_canvas_check.grid(row=1, column=0, columnspan=3, sticky="w", pady=(3, 0))
        if register_tooltip:
            register_tooltip(self.restore_canvas_check, _RESTORE_TIP)

        self.compare_target_entry, self.btn_compare_atlas = path_row(
            self.compare_panel, 0, "Target:", self.compare_target_var, "Atlas...",
            lambda: self._open(self.compare_target_var),
        )
        self.btn_compare_folder = last_button(
            self.compare_panel, 0, "Folder...", lambda: self._directory(self.compare_target_var)
        )
        self.compare_target_page_entry, self.btn_compare_target_page = path_row(
            self.compare_panel, 1, "Target Page (opt):", self.compare_target_page_var, "Page...",
            lambda: self._open(self.compare_target_page_var, page=True), _PAGE_TIP,
        )
        self.btn_clear_compare_target_page = last_button(
            self.compare_panel, 1, "Clear", lambda: self.compare_target_page_var.set("")
        )
        self.rebuild_sprites_entry, self.btn_rebuild_sprites = path_row(
            self.rebuild_panel, 0, "Sprites Folder:", self.rebuild_sprites_var, "Browse...",
            lambda: self._directory(self.rebuild_sprites_var), _SPRITES_TIP,
        )
        self.rebuild_output_entry, self.btn_rebuild_output = path_row(
            self.rebuild_panel, 1, "Output (new):", self.rebuild_output_var, "Browse...",
            lambda: self._directory(self.rebuild_output_var, new=True), _OUTPUT_TIP,
        )

    def _build_results(self, colors: Mapping[str, str]) -> None:
        strip = ttk.Frame(self.content)
        strip.grid(row=1, column=0, sticky="ew", pady=5)
        strip.columnconfigure(0, weight=1)
        self.summary_label = ttk.Label(strip, textvariable=self.summary_var, width=1, wraplength=360)
        self.summary_label.grid(row=0, column=0, sticky="ew")
        ttk.Label(strip, text="Filter:").grid(row=0, column=1, padx=5)
        self.filter_entry = ttk.Entry(strip, textvariable=self.filter_var, width=18)
        self.filter_entry.grid(row=0, column=2)
        self.status_filter_combo = ttk.Combobox(
            strip, textvariable=self.status_filter_var, values=ATLAS_STATUS_FILTERS, state="readonly", width=16
        )
        self.status_filter_combo.grid(row=0, column=3, padx=(6, 0))
        self.diagnostics_label = ttk.Label(
            strip, textvariable=self.diagnostics_var, foreground=colors["warn"], width=1, wraplength=760
        )
        self.diagnostics_label.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(3, 0))
        self.diagnostics_label.grid_remove()
        strip.bind("<Configure>", self._schedule_layout, add="+")

        table = ttk.Frame(self.content)
        table.grid(row=2, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        columns = ("name", "page", "size", "status", "detail")
        self.tree = ttk.Treeview(table, columns=columns, show="headings", height=6)
        for key, width in zip(columns, (210, 130, 140, 165, 220)):
            self.tree.heading(key, text=key.title(), anchor="w")
            self.tree.column(key, width=width, minwidth=80, stretch=key in ("name", "detail"))
        ybar = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        xbar = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")

        # Tab traversal can reach controls below the visible part of the canvas.
        stack: list[tk.Misc] = [self.content]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, (ttk.Entry, ttk.Button, ttk.Checkbutton, ttk.Treeview)):
                widget.bind("<FocusIn>", self._reveal_focus, add="+")

    def _schedule_layout(self, _event: tk.Event | None = None) -> None:
        if not self._disposed and self._layout_after_id is None:
            self._layout_after_id = self.frame.after_idle(self._sync_layout)

    def _sync_layout(self) -> None:
        self._layout_after_id = None
        if self._disposed:
            return
        width = self.canvas.winfo_width()
        viewport = self.canvas.winfo_height()
        needed = self.content.winfo_reqheight()
        self.canvas.itemconfigure(self._content_window, width=width, height=max(viewport, needed))
        for label in (self.summary_label, self.diagnostics_label):
            available = label.winfo_width()
            if available > 1 and str(label.cget("wraplength")) != str(available):
                label.configure(wraplength=available)
        if needed > viewport:
            # Align the last scroll position to the wheel helper's pixel increment.
            step = self.scroll_controller.scroll_step_px
            extent = viewport + ((needed - viewport + step - 1) // step) * step
            self.scrollbar.grid()
        else:
            extent = viewport
            self.scrollbar.grid_remove()
            self.canvas.yview_moveto(0)
        self.canvas.configure(scrollregion=(0, 0, width, extent))

    def _reveal_focus(self, event: tk.Event) -> None:
        if self._disposed:
            return
        top = event.widget.winfo_rooty() - self.canvas.winfo_rooty()
        bottom = top + event.widget.winfo_height()
        height = self.canvas.winfo_height()
        step = self.scroll_controller.scroll_step_px
        if top < 0 or (bottom > height and event.widget.winfo_height() > height):
            self.canvas.yview_scroll(top // step, "units")
        elif bottom > height:
            self.canvas.yview_scroll((bottom - height + step - 1) // step, "units")

    def _open(self, var: tk.StringVar, *, page: bool = False) -> None:
        if self._disposed or self.btn_run.instate(["disabled"]):
            return
        picker = self._pick_open_file or filedialog.askopenfilename
        value = picker(
            title="Select page PNG" if page else "Select atlas metadata",
            filetypes=ATLAS_PAGE_FILETYPES if page else ATLAS_METADATA_FILETYPES,
        )
        if value and not self._disposed:
            var.set(value)

    def _directory(self, var: tk.StringVar, *, new: bool = False) -> None:
        if self._disposed or self.btn_run.instate(["disabled"]):
            return
        title = "Enter a new output folder name" if new else "Select tight sprites folder"
        if self._pick_directory:
            value = self._pick_directory(title=title, mustexist=not new)
        elif new:
            # Windows' folder picker normally selects existing directories. Ask
            # for a path without creating it, leaving exclusive creation to the worker.
            value = filedialog.asksaveasfilename(title=title, confirmoverwrite=False)
        else:
            value = filedialog.askdirectory(title=title, mustexist=True)
        if value and not self._disposed:
            var.set(value)

    def current_operation(self) -> str:
        return self.mode_var.get().strip().lower()

    def _show_mode(self) -> None:
        operation = self.current_operation()
        for key, panel in self._panels.items():
            if key == operation:
                panel.grid()
            else:
                panel.grid_remove()
        self.mode_hint.configure(text=_HINTS.get(operation, "Select an operation."))
        self.btn_run.configure(text=f"Run {operation.title()}")
        if operation == "compare":
            self._sync_target_page()
        self._schedule_layout()

    def _sync_target_page(self) -> None:
        if self.btn_run.instate(["disabled"]):
            return
        folder = _is_folder(self.compare_target_var.get().strip())
        for widget in (
            self.compare_target_page_entry, self.btn_compare_target_page, self.btn_clear_compare_target_page
        ):
            widget.configure(state="disabled" if folder else "normal")

    def _invalid(self, message: str) -> bool:
        notify = self._notify_error or messagebox.showerror
        notify("Atlas", message)
        return False

    def inspect(self) -> bool:
        if self._disposed or self.btn_inspect.instate(["disabled"]):
            return False
        metadata = self.metadata_var.get().strip()
        if not metadata:
            return self._invalid("Select atlas metadata first.")
        self._on_inspect(AtlasInspectRequest(metadata, self.page_var.get().strip() or None))
        return True

    def submit(self) -> bool:
        if self._disposed or self.btn_run.instate(["disabled"]):
            return False
        metadata = self.metadata_var.get().strip()
        if not metadata:
            return self._invalid("Select atlas metadata first.")
        operation = self.current_operation()
        page = self.page_var.get().strip() or None
        if operation == "slice":
            output = self.slice_output_var.get().strip()
            if not output:
                return self._invalid("Enter a new output folder for the sliced sprites.")
            request = AtlasOperationRequest(
                operation, metadata, page, restore_canvas=self.restore_canvas_var.get(), output_dir=output
            )
        elif operation == "compare":
            target = self.compare_target_var.get().strip()
            if not target:
                return self._invalid("Select a target atlas or sprites folder.")
            self._sync_target_page()
            target_page = self.compare_target_page_var.get().strip() or None
            if self.compare_target_page_entry.instate(["disabled"]):
                target_page = None
            request = AtlasOperationRequest(
                operation, metadata, page, target_path=target, target_page_override=target_page
            )
        elif operation == "rebuild":
            sprites = self.rebuild_sprites_var.get().strip()
            output = self.rebuild_output_var.get().strip()
            if not sprites:
                return self._invalid("Select a folder of tight replacement sprites.")
            if not output:
                return self._invalid("Enter a new output folder for the rebuilt pages.")
            request = AtlasOperationRequest(operation, metadata, page, sprites_dir=sprites, output_dir=output)
        else:
            return self._invalid("Select Slice, Compare or Rebuild.")
        self._on_submit(request)
        return True

    def set_inspect_result(
        self, *, format_name: str, page_count: int, region_count: int,
        rows: Sequence[AtlasRow], diagnostics: Sequence[str] = (),
    ) -> None:
        if self._disposed:
            return
        kind = "Spine" if format_name == "spine" else f"NGUI ({format_name})"
        pages = "page" if page_count == 1 else "pages"
        sprites = "sprite" if region_count == 1 else "sprites"
        self.summary_var.set(f"{kind} · {page_count} {pages} · {region_count} {sprites}")
        self.run_status_var.set(f"Inspected {region_count} {sprites}.")
        self._set_diagnostics(diagnostics)
        self.set_rows(rows)

    def set_operation_result(
        self, *, operation: str, counts: Mapping[str, int],
        rows: Sequence[AtlasRow], diagnostics: Sequence[str] = (),
    ) -> None:
        if self._disposed:
            return
        totals = " · ".join(f"{key}={value}" for key, value in counts.items())
        self.summary_var.set(f"{operation.title()} ok · {totals}")
        self.run_status_var.set(f"{operation.title()} complete. See results below the inputs.")
        self._set_diagnostics(diagnostics)
        self.set_rows(rows)

    def set_running(self, operation: str) -> None:
        if not self._disposed:
            self.run_status_var.set(f"Running {operation.title()}...")

    def set_cancelled(self, operation: str) -> None:
        if not self._disposed:
            self.run_status_var.set(f"{operation.title()} cancelled.")
            self.summary_var.set("Atlas operation cancelled.")
            self._set_diagnostics(())
            self.set_rows(())

    def set_error(self, operation: str, message: str) -> None:
        if not self._disposed:
            self.run_status_var.set(f"{operation.title()} failed. See details below the inputs.")
            self.summary_var.set(f"{operation.title()} failed.")
            self._set_diagnostics((message,))
            self.set_rows(())

    def _set_diagnostics(self, diagnostics: Sequence[str]) -> None:
        # Keep the table reachable even for many PMA pages. The log has every warning.
        text = " · ".join(diagnostics[:2])
        if len(diagnostics) > 2 or len(text) > 360:
            text = text[:360] + "... See Log for details."
        self.diagnostics_var.set(text)
        if text:
            self.diagnostics_label.grid()
        else:
            self.diagnostics_label.grid_remove()
        self._schedule_layout()

    def set_rows(self, rows: Sequence[AtlasRow]) -> None:
        if self._disposed:
            return
        self._cancel_timer("_filter_after_id")
        self._all_rows = tuple((*row, _status_bucket(row[3])) for row in rows[:_MAX_ROWS])
        if len(rows) > _MAX_ROWS:
            self.run_status_var.set(f"Showing the first {_MAX_ROWS:,} of {len(rows):,} results.")
        self._start_render()

    def _schedule_filter(self) -> None:
        self._cancel_timer("_filter_after_id")
        self._cancel_timer("_render_after_id")
        self._render_generation += 1
        self._filter_after_id = self.frame.after(100, self._start_render)

    def _start_render(self) -> None:
        self._filter_after_id = None
        if self._disposed:
            return
        self._cancel_timer("_render_after_id")
        self._render_generation += 1
        generation = self._render_generation
        self.tree.delete(*self.tree.get_children())
        query = self.filter_var.get().strip().casefold()
        bucket = self.status_filter_var.get()
        rows = self._all_rows

        def insert_batch(offset: int = 0) -> None:
            if self._disposed or generation != self._render_generation:
                return
            self._render_after_id = None
            end = min(offset + _BATCH_SIZE, len(rows))
            for row in rows[offset:end]:
                if bucket != "All" and bucket != row[5]:
                    continue
                if query and not any(query in field.casefold() for field in row[:5]):
                    continue
                self.tree.insert("", "end", values=row[:5])
            if end < len(rows):
                self._render_after_id = self.frame.after(1, insert_batch, end)

        insert_batch()

    def _watch(self, var: tk.Variable, callback: Callable[[], None]) -> None:
        token = var.trace_add("write", lambda *_: callback())
        self._trace_bindings.append((var, token))

    def _cancel_timer(self, name: str) -> None:
        handle = getattr(self, name)
        if handle is not None:
            try:
                self.frame.after_cancel(handle)
            except tk.TclError:
                pass
            setattr(self, name, None)

    @property
    def is_disposed(self) -> bool:
        return self._disposed

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self.frame:
            self.dispose()

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._render_generation += 1
        for name in ("_layout_after_id", "_filter_after_id", "_render_after_id"):
            self._cancel_timer(name)
        self.scroll_controller.cleanup()
        for var, token in self._trace_bindings:
            try:
                var.trace_remove("write", token)
            except tk.TclError:
                pass
        self._trace_bindings.clear()
        self._all_rows = ()
