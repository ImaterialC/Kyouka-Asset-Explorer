"""Opt-in bundle name previews. The application owns the plans and disk operations."""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from tkinter import filedialog, messagebox, ttk

from .palette import COLORS
from .tooltips import HoverTooltip

RENAME_MODE_LABELS: tuple[tuple[str, str], ...] = (
    ("auto", "Auto (storydata + lipsync)"),
    ("storydata", "Force storydata"),
    ("lipsyncothers", "Force lipsyncothers"),
)
RENAME_STATUS_FILTERS = ("All", "Actionable", "Completed", "Skipped / Issues", "Already Canonical")
BundleRenameRow = tuple[str, str, str, str, str]
_BATCH_SIZE = 200
_MAX_ROWS = 20_000


@dataclass(frozen=True)
class BundleRenameDialogRequest:
    root_dir: str
    mode: str
    apply: bool = False


@dataclass(frozen=True)
class BundleRevertDialogRequest:
    root_dir: str
    apply: bool = False


@dataclass(frozen=True)
class _ReadyPreview:
    action: str
    root_dir: str
    mode: str
    actionable_count: int
    skipped_count: int
    batch_id: str | None


def _status_bucket(status: str) -> str:
    if status in ("rename", "revert"):
        return "Actionable"
    if status in ("renamed", "reverted"):
        return "Completed"
    if status in ("collision", "skipped_unsafe", "missing", "modified_skip", "error"):
        return "Skipped / Issues"
    if status == "already_canonical":
        return "Already Canonical"
    return "All"


def _compute_dialog_geometry(screen_w: int, screen_h: int) -> tuple[int, int, int, int]:
    if screen_w <= 0 or screen_h <= 0:
        return 920, 580, 680, 440
    avail_w = max(360, screen_w - 40)
    avail_h = max(260, screen_h - 80)
    return min(920, avail_w), min(580, avail_h), min(680, avail_w), min(440, avail_h)


def _wrap_label(label: ttk.Label) -> None:
    label.bind("<Configure>", lambda event: label.configure(wraplength=max(1, event.width - 4)))


class BundleRenamerDialog:
    display_limit = _MAX_ROWS

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_rename: Callable[[BundleRenameDialogRequest], None],
        on_revert: Callable[[BundleRevertDialogRequest], None],
        on_invalidate: Callable[[], None],
        on_closed: Callable[[], None],
        on_cancel: Callable[[], None] | None = None,
        root_dir: str = "",
        confirm_action: Callable[[str, str], bool] | None = None,
        pick_directory: Callable[..., str] | None = None,
        register_tooltip: Callable[[tk.Widget, str], None] | None = None,
        colors: Mapping[str, str] = COLORS,
    ) -> None:
        self._on_rename = on_rename
        self._on_revert = on_revert
        self._on_invalidate = on_invalidate
        self._on_closed = on_closed
        self._on_cancel = on_cancel
        self._confirm_action = confirm_action
        self._pick_directory = pick_directory or filedialog.askdirectory
        self._running = self._app_busy = self._disposed = False
        self._ready_preview: _ReadyPreview | None = None
        self._trace_bindings: list[tuple[tk.Variable, str]] = []
        self._tooltips: list[HoverTooltip] = []
        self._all_rows: tuple[BundleRenameRow, ...] = ()
        self._filter_after_id: str | None = None
        self._render_after_id: str | None = None
        self._render_generation = 0

        self.win = tk.Toplevel(parent)
        self.win.title("Normalize Existing Bundle Names")
        self.win.transient(parent)
        w, h, min_w, min_h = _compute_dialog_geometry(
            self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        )
        self.win.geometry(f"{w}x{h}")
        self.win.minsize(min_w, min_h)
        self.win.columnconfigure(0, weight=1)
        self.win.rowconfigure(2, weight=1)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda _event: self.close())
        self.win.bind("<Destroy>", self._on_destroy, add="+")

        self.root_var = tk.StringVar(master=self.win, value=root_dir)
        self.mode_label_var = tk.StringVar(master=self.win, value=RENAME_MODE_LABELS[0][1])
        self.filter_var = tk.StringVar(master=self.win)
        self.status_filter_var = tk.StringVar(master=self.win, value="All")
        self.summary_var = tk.StringVar(master=self.win)
        self.diagnostics_var = tk.StringVar(master=self.win)
        self._status = "Preview before applying changes."
        self.status_var = tk.StringVar(master=self.win, value=self._status)
        self._build_inputs(colors)
        self._build_results(colors)
        self._build_actions()
        self._attach_tooltips(register_tooltip)
        for var in (self.root_var, self.mode_label_var):
            self._trace_bindings.append((var, var.trace_add("write", self._invalidate)))
        for var in (self.filter_var, self.status_filter_var):
            self._trace_bindings.append((var, var.trace_add("write", self._schedule_filter)))
        self._sync_controls()

    def _build_inputs(self, colors: Mapping[str, str]) -> None:
        card = ttk.LabelFrame(self.win, text="Target Folder & Family", padding=(6, 4))
        card.grid(row=0, column=0, sticky="ew", padx=8, pady=5)
        card.columnconfigure(1, weight=1)
        ttk.Label(card, text="Folder:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.root_entry = ttk.Entry(card, textvariable=self.root_var, width=1)
        self.root_entry.grid(row=0, column=1, sticky="ew")
        self.btn_browse = ttk.Button(card, text="Browse...", command=self._browse)
        self.btn_browse.grid(row=0, column=2, padx=(6, 0))
        ttk.Label(card, text="Family:").grid(row=1, column=0, sticky="w")
        self.mode_combo = ttk.Combobox(
            card, textvariable=self.mode_label_var, state="readonly", width=26,
            values=tuple(label for _, label in RENAME_MODE_LABELS),
        )
        self.mode_combo.grid(row=1, column=1, sticky="w", pady=4)
        previews = ttk.Frame(card)
        previews.grid(row=2, column=0, columnspan=3, sticky="ew")
        previews.columnconfigure(2, weight=1)
        self.btn_preview_rename = ttk.Button(
            previews, text="Preview Renames", style="Primary.TButton", command=self.preview_rename
        )
        self.btn_preview_rename.grid(row=0, column=0)
        self.btn_preview_revert = ttk.Button(previews, text="Preview Revert", command=self.preview_revert)
        self.btn_preview_revert.grid(row=0, column=1, padx=6)
        hint = ttk.Label(
            previews, text="Dry-run first — raw bytes stay unchanged.", foreground=colors["muted"],
            width=1, anchor="e", wraplength=440,
        )
        hint.grid(row=0, column=2, sticky="ew")
        _wrap_label(hint)

    def _build_results(self, colors: Mapping[str, str]) -> None:
        strip = ttk.Frame(self.win)
        strip.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 5))
        strip.columnconfigure(0, weight=1)
        self.summary_label = ttk.Label(strip, textvariable=self.summary_var, width=1, wraplength=360)
        self.summary_label.grid(row=0, column=0, sticky="ew")
        _wrap_label(self.summary_label)
        ttk.Label(strip, text="Filter:").grid(row=0, column=1, padx=5)
        self.filter_entry = ttk.Entry(strip, textvariable=self.filter_var, width=14)
        self.filter_entry.grid(row=0, column=2)
        self.status_filter_combo = ttk.Combobox(
            strip, textvariable=self.status_filter_var, values=RENAME_STATUS_FILTERS,
            state="readonly", width=16,
        )
        self.status_filter_combo.grid(row=0, column=3, padx=(6, 0))
        self.diagnostics_label = ttk.Label(
            strip, textvariable=self.diagnostics_var, foreground=colors["warn"], width=1, wraplength=760
        )
        self.diagnostics_label.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(3, 0))
        self.diagnostics_label.grid_remove()
        _wrap_label(self.diagnostics_label)

        table = ttk.Frame(self.win)
        table.grid(row=2, column=0, sticky="nsew", padx=8)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        columns = ("current", "target", "family", "status", "notes")
        self.tree = ttk.Treeview(table, columns=columns, show="headings", height=7)
        for key, width in zip(columns, (235, 235, 135, 160, 220)):
            self.tree.heading(key, text=key.title(), anchor="w")
            self.tree.column(key, width=width, minwidth=100, stretch=key in ("current", "target"))
        ybar = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        xbar = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")

    def _build_actions(self) -> None:
        self.action_row = bar = ttk.Frame(self.win, style="Card.TFrame", padding=(6, 4))
        bar.grid(row=3, column=0, sticky="ew", pady=(5, 0))
        bar.columnconfigure(0, weight=1)
        self.status_label = ttk.Label(bar, textvariable=self.status_var, width=1, wraplength=300)
        self.status_label.grid(row=0, column=0, sticky="ew")
        _wrap_label(self.status_label)
        self.btn_cancel = ttk.Button(bar, text="Cancel", state="disabled", command=self._on_cancel)
        self.btn_apply_rename = ttk.Button(
            bar, text="Apply Renames", style="Primary.TButton", state="disabled", command=self.apply_rename
        )
        self.btn_apply_revert = ttk.Button(
            bar, text="Revert Batch", state="disabled", command=self.apply_revert
        )
        self.btn_close = ttk.Button(bar, text="Close", command=self.close)
        for index, button in enumerate(
            (self.btn_cancel, self.btn_apply_rename, self.btn_apply_revert, self.btn_close), start=1
        ):
            button.grid(row=0, column=index, padx=(4, 0))

    def _attach_tooltips(self, register: Callable[[tk.Widget, str], None] | None) -> None:
        folder_tip = (
            "Folder to scan for legacy .unity3d bundle names. "
            "Game installation directories and linked folders are rejected."
        )
        tips = {
            self.root_entry: folder_tip,
            self.btn_browse: folder_tip,
            self.mode_combo: (
                "Auto scans a/storydata and a/lipsyncothers under the selected folder. "
                "Forced modes scan recursively for one family."
            ),
            self.btn_preview_rename: "Read-only dry-run scan. Writes no lock, journal, or database files.",
            self.btn_apply_rename: (
                "Rename previewed files using no-clobber rules and record an undo batch. "
                "Re-preview after editing folder or family."
            ),
            self.btn_preview_revert: (
                "Read-only preview of undoing the latest recorded rename batch after verifying sizes and SHA-256."
            ),
            self.btn_apply_revert: (
                "Restore the previewed batch to its original filenames. "
                "Edited, missing, or colliding files are skipped safely."
            ),
            self.btn_cancel: "Request cancellation of the active bundle rename or revert task.",
        }
        for widget, tip in tips.items():
            if register is not None:
                register(widget, tip)
            else:
                self._tooltips.append(HoverTooltip(widget, lambda _event, text=tip: text, delay_ms=90))

    @property
    def is_disposed(self) -> bool:
        return self._disposed

    def current_mode(self) -> str:
        label = self.mode_label_var.get()
        return next((mode for mode, text in RENAME_MODE_LABELS if text == label), "")

    def _browse(self) -> None:
        folder = self._pick_directory(
            parent=self.win, title="Choose bundle folder", initialdir=self.root_var.get(), mustexist=True
        )
        if folder and not self._disposed:
            self.root_var.set(folder)

    def _invalidate(self, *_: str) -> None:
        self._ready_preview = None
        self._on_invalidate()
        if not self._running:
            self._status = "Preview before applying changes."
            self.status_var.set(self._status)
            if self._all_rows or self.summary_var.get() or self.diagnostics_var.get():
                self._show_results("", (), ())
        self._sync_controls()

    def set_app_busy(self, busy: bool) -> None:
        """Block dispatch during unrelated jobs without arming their Cancel button."""
        if self._disposed:
            return
        self._app_busy = busy
        if busy and not self._running and self._ready_preview is not None:
            self._ready_preview = None
            self._on_invalidate()
            self._status = "Preview cleared while another task runs — preview again when ready."
            self.status_var.set(self._status)
        self._sync_controls()

    def _sync_controls(self) -> None:
        if self._disposed:
            return
        idle = not self._running and not self._app_busy
        self.root_entry.configure(state="normal" if idle else "disabled")
        self.btn_browse.configure(state="normal" if idle else "disabled")
        self.mode_combo.configure(state="readonly" if idle else "disabled")
        can_preview = idle and self.root_var.get().strip() and self.current_mode()
        for button in (self.btn_preview_rename, self.btn_preview_revert):
            button.configure(state="normal" if can_preview else "disabled")
        ready = self._ready_preview.action if idle and self._ready_preview else None
        self.btn_apply_rename.configure(state="normal" if ready == "rename" else "disabled")
        self.btn_apply_revert.configure(state="normal" if ready == "revert" else "disabled")
        self.btn_cancel.configure(state="normal" if self._running and self._on_cancel else "disabled")

    def preview_rename(self) -> None:
        if not self._disposed and not self.btn_preview_rename.instate(["disabled"]):
            self._on_rename(BundleRenameDialogRequest(self.root_var.get(), self.current_mode()))

    def preview_revert(self) -> None:
        if not self._disposed and not self.btn_preview_revert.instate(["disabled"]):
            self._on_revert(BundleRevertDialogRequest(self.root_var.get()))

    def apply_rename(self) -> None:
        self._apply("rename")

    def apply_revert(self) -> None:
        self._apply("revert")

    def _apply(self, action: str) -> None:
        ready = self._ready_preview
        if self._disposed or self._running or self._app_busy or not ready or ready.action != action:
            return
        title = "Apply Renames" if action == "rename" else "Revert Batch"
        verb = "Rename" if action == "rename" else "Restore"
        noun = "file" if ready.actionable_count == 1 else "files"
        message = f"{verb} {ready.actionable_count} {noun} in the full preview?\n{ready.root_dir}"
        if ready.batch_id:
            message += f"\nBatch: {ready.batch_id}"
        if ready.skipped_count:
            message += f"\nSkipped or conflicting files: {ready.skipped_count}"
        message += "\n\nFilters and display limits do not restrict this operation."
        confirmed = (
            self._confirm_action(title, message) if self._confirm_action
            else messagebox.askyesno(title, message, parent=self.win, default="no")
        )
        # A modal confirmation runs a nested Tk event loop.
        if confirmed is not True or self._disposed or self._app_busy or self._ready_preview is not ready:
            return
        if action == "rename":
            self._on_rename(BundleRenameDialogRequest(ready.root_dir, ready.mode, apply=True))
        else:
            self._on_revert(BundleRevertDialogRequest(ready.root_dir, apply=True))

    def set_running(self, label: str) -> None:
        if self._disposed:
            return
        self._running = True
        self._ready_preview = None
        self._status = label
        self.status_var.set(label)
        self._sync_controls()

    def set_preview_result(
        self, *, action: str, root_dir: str, mode: str, actionable_count: int,
        skipped_count: int = 0, summary: str, rows: Sequence[BundleRenameRow],
        batch_id: str | None = None, diagnostics: Sequence[str] = (), total_count: int | None = None,
    ) -> None:
        if self._disposed:
            return
        self._ready_preview = None
        status = "No actionable files."
        valid_action = action == "rename" or (action == "revert" and batch_id)
        if (root_dir, mode) != (self.root_var.get(), self.current_mode()):
            status = "Inputs changed. Preview again."
        elif actionable_count > 0 and root_dir.strip() and mode and valid_action:
            self._ready_preview = _ReadyPreview(
                action, root_dir, mode, actionable_count, skipped_count, batch_id
            )
            status = f"{actionable_count:,} ready to {action}."
        self._finish(status, summary, rows, diagnostics, total_count)

    def set_execution_result(
        self, *, summary: str, rows: Sequence[BundleRenameRow], diagnostics: Sequence[str] = (),
        status: str = "Finished", total_count: int | None = None,
    ) -> None:
        self._ready_preview = None
        self._finish(status, summary, rows, diagnostics, total_count)

    def set_cancelled(
        self, *, summary: str = "Operation cancelled.", rows: Sequence[BundleRenameRow] = (),
        diagnostics: Sequence[str] = (), total_count: int | None = None,
    ) -> None:
        self._ready_preview = None
        self._finish("Cancelled. Preview again.", summary, rows, diagnostics, total_count)

    def set_error(self, message: str) -> None:
        self._ready_preview = None
        self._finish("Failed. Preview again.", "", (), (message,))

    def _finish(
        self, status: str, summary: str, rows: Sequence[BundleRenameRow], diagnostics: Sequence[str],
        total_count: int | None = None,
    ) -> None:
        if self._disposed:
            return
        self._running = False
        self._status = status
        self._sync_controls()
        self._show_results(summary, rows, diagnostics, total_count)

    def _show_results(
        self, summary: str, rows: Sequence[BundleRenameRow], diagnostics: Sequence[str],
        total_count: int | None = None,
    ) -> None:
        self.summary_var.set(summary)
        text = " · ".join(" ".join(item.split()) for item in diagnostics[:2])
        if len(diagnostics) > 2 or len(text) > 360:
            text = text[:360] + "... See Log for details."
        self.diagnostics_var.set(text)
        if text:
            self.diagnostics_label.grid()
        else:
            self.diagnostics_label.grid_remove()
        self.set_rows(rows, total_count=total_count)

    def set_rows(self, rows: Sequence[BundleRenameRow], *, total_count: int | None = None) -> None:
        if self._disposed:
            return
        self._cancel_timers()
        self._all_rows = tuple(rows[:_MAX_ROWS])
        total = max(len(rows), total_count or 0)
        status = self._status
        if total > len(self._all_rows):
            status += f" Showing the first {len(self._all_rows):,} of {total:,} rows."
        self.status_var.set(status)
        self._start_render()

    def _cancel_timers(self) -> None:
        self._render_generation += 1
        for handle in (self._filter_after_id, self._render_after_id):
            if handle is not None:
                try:
                    self.win.after_cancel(handle)
                except tk.TclError:
                    pass
        self._filter_after_id = self._render_after_id = None

    def _schedule_filter(self, *_: str) -> None:
        self._cancel_timers()
        self._filter_after_id = self.win.after(100, self._start_render)

    def _start_render(self) -> None:
        self._filter_after_id = None
        if self._disposed:
            return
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
                if bucket != "All" and bucket != _status_bucket(row[3]):
                    continue
                if query and not any(query in field.casefold() for field in row):
                    continue
                self.tree.insert("", "end", values=row)
            if end < len(rows):
                self._render_after_id = self.win.after(1, insert_batch, end)

        insert_batch()

    def close(self) -> None:
        if not self._disposed:
            self.dispose()
            self.win.destroy()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self.win:
            self.dispose()

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._cancel_timers()
        for var, token in self._trace_bindings:
            try:
                var.trace_remove("write", token)
            except (tk.TclError, ValueError):
                pass
        self._trace_bindings.clear()
        self._all_rows = ()
        self._ready_preview = None
        for tooltip in self._tooltips:
            tooltip._hide()
        self._tooltips.clear()
        self._on_closed()
