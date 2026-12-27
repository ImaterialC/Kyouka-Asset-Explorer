"""Regression coverage for the Converter Atlas view and its GUI wiring."""
from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import tempfile
import threading
import tkinter as tk
import unittest
from dataclasses import FrozenInstanceError, asdict
from pathlib import Path
from tkinter import ttk
from unittest.mock import Mock, patch

from PIL import Image

from src.atlas_utility import AtlasCancelled
from src.cli import main as cli_main
from src.config import RuntimeSettings
from src.gui import KyoukaAssetExplorerApp
from src.ui.atlas_tab import (
    ATLAS_MODES,
    ATLAS_STATUS_FILTERS,
    AtlasInspectRequest,
    AtlasOperationRequest,
    AtlasTab,
)

_FORBIDDEN_IMPORTS = {
    "PIL",
    "UnityPy",
    "atlas_utility",
    "config",
    "dataminer",
    "gui",
    "pystray",
}
_RAW_JAPANESE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
    r"\U00020000-\U0002fa1f\uff66-\uff9d]"
)


def _create_root(test: unittest.TestCase) -> tk.Tk:
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        test.skipTest(f"Native Tk is unavailable: {exc}")
    test.addCleanup(root.destroy)
    return root


def _pump(root: tk.Tk, milliseconds: int = 150) -> None:
    root.after(milliseconds, root.quit)
    root.mainloop()


def _write_atlas(root: Path) -> tuple[Path, Path, Path]:
    page = root / "source.png"
    metadata = root / "source.atlas.json"
    sprites = root / "replacements"
    sprites.mkdir()
    source = Image.new("RGBA", (6, 3), (10, 20, 30, 255))
    source.putpixel((0, 0), (40, 50, 60, 128))
    source.save(page)
    metadata.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "source_type": "NGUI.UIAtlas",
                "coordinate_origin": "top_left_pixels",
                "sprite_count": 2,
                "texture_width": 6,
                "texture_height": 3,
                "sprites": [
                    {"name": "banner", "x": 0, "y": 0, "width": 2, "height": 2},
                    {"name": "badge", "x": 3, "y": 0, "width": 2, "height": 2},
                ],
            }
        ),
        encoding="utf-8",
    )
    Image.new("RGBA", (2, 2), (220, 110, 30, 200)).save(sprites / "banner.png")
    return metadata, page, sprites


class AtlasTabTests(unittest.TestCase):
    def _make_tab(self):
        root = _create_root(self)
        submitted: list[AtlasOperationRequest] = []
        inspected: list[AtlasInspectRequest] = []
        errors: list[tuple[str, str]] = []
        tooltips: list[tuple[tk.Misc, str]] = []
        tab = AtlasTab(
            root,
            on_submit=submitted.append,
            on_inspect=inspected.append,
            register_tooltip=lambda widget, text: tooltips.append((widget, text)),
            pick_open_file=lambda **_kwargs: "",
            pick_directory=lambda **_kwargs: "",
            notify_error=lambda title, message: errors.append((title, message)),
        )
        tab.frame.pack(fill="both", expand=True)
        root.update()
        return root, tab, submitted, inspected, errors, tooltips

    def test_picker_cancellation_requests_snapshots_and_mode_panels(self) -> None:
        root, tab, submitted, inspected, _errors, _tooltips = self._make_tab()
        tab.metadata_var.set("unchanged.json")
        tab.page_var.set("unchanged.png")
        tab._open(tab.metadata_var)
        tab._open(tab.page_var, page=True)
        tab._directory(tab.slice_output_var, new=True)
        self.assertEqual(tab.metadata_var.get(), "unchanged.json")
        self.assertEqual(tab.page_var.get(), "unchanged.png")
        self.assertEqual(tab.slice_output_var.get(), "")

        tab.metadata_var.set("  source.json  ")
        tab.page_var.set("  page.png  ")
        self.assertTrue(tab.inspect())
        self.assertEqual(inspected, [AtlasInspectRequest("source.json", "page.png")])
        inspect_request = inspected[0]
        with self.assertRaises(FrozenInstanceError):
            inspect_request.metadata_path = "changed.json"  # type: ignore[misc]
        tab.metadata_var.set("later.json")
        tab.page_var.set("")
        self.assertEqual(inspect_request, AtlasInspectRequest("source.json", "page.png"))

        for mode, panel in zip(ATLAS_MODES, (tab.slice_panel, tab.compare_panel, tab.rebuild_panel)):
            with self.subTest(mode=mode):
                tab.mode_var.set(mode)
                root.update()
                self.assertEqual(tab.current_operation(), mode.casefold())
                self.assertEqual(tab.btn_run.cget("text"), f"Run {mode}")
                self.assertEqual(
                    [candidate.winfo_manager() == "grid" for candidate in tab._panels.values()],
                    [candidate is panel for candidate in tab._panels.values()],
                )

        tab.mode_var.set("Slice")
        tab.metadata_var.set("meta.json")
        tab.page_var.set("")
        tab.restore_canvas_var.set(True)
        tab.slice_output_var.set("output")
        self.assertTrue(tab.submit())
        self.assertEqual(
            submitted[-1],
            AtlasOperationRequest(
                "slice", "meta.json", restore_canvas=True, output_dir="output"
            ),
        )
        with self.assertRaises(FrozenInstanceError):
            submitted[-1].output_dir = "changed"  # type: ignore[misc]
        tab.slice_output_var.set("later-output")
        tab.restore_canvas_var.set(False)
        self.assertEqual(submitted[-1].output_dir, "output")
        self.assertTrue(submitted[-1].restore_canvas)

    def test_validation_folder_target_disables_page_override_and_tooltips(self) -> None:
        root, tab, submitted, inspected, errors, tooltips = self._make_tab()
        self.assertGreaterEqual(len(tooltips), 10)
        self.assertIn(tab.page_entry, [widget for widget, _text in tooltips])
        self.assertIn(tab.restore_canvas_check, [widget for widget, _text in tooltips])

        self.assertFalse(tab.inspect())
        self.assertFalse(tab.submit())
        self.assertEqual(submitted, [])
        self.assertEqual(inspected, [])
        self.assertEqual(len(errors), 2)

        with tempfile.TemporaryDirectory() as temp:
            tab.mode_var.set("Compare")
            tab.metadata_var.set("meta.json")
            tab.compare_target_var.set(temp)
            tab.compare_target_page_var.set("ignored.png")
            root.update()
            for widget in (
                tab.compare_target_page_entry,
                tab.btn_compare_target_page,
                tab.btn_clear_compare_target_page,
            ):
                self.assertTrue(widget.instate(["disabled"]))
            self.assertTrue(tab.submit())
            self.assertIsNone(submitted[-1].target_page_override)
            self.assertEqual(submitted[-1].target_path, temp)

        tab.mode_var.set("Compare")
        tab.compare_target_var.set("target.atlas")
        root.update()
        self.assertFalse(tab.compare_target_page_entry.instate(["disabled"]))
        tab.compare_target_page_var.set(" target.png ")
        self.assertTrue(tab.submit())
        self.assertEqual(submitted[-1].target_page_override, "target.png")

        tab.mode_var.set("Rebuild")
        self.assertFalse(tab.submit())
        self.assertEqual(len(submitted), 2)

    def test_result_states_diagnostics_filter_debounce_and_batched_rendering(self) -> None:
        root, tab, _submitted, _inspected, _errors, _tooltips = self._make_tab()
        tab.set_inspect_result(
            format_name="spine",
            page_count=1,
            region_count=2,
            rows=[("banner", "page.png", "2 x 2", "Ready", "(0, 0)")],
        )
        self.assertEqual(tab.summary_var.get(), "Spine · 1 page · 2 sprites")
        self.assertNotEqual(tab.diagnostics_label.winfo_manager(), "grid")
        tab.set_inspect_result(
            format_name="spine",
            page_count=1,
            region_count=2,
            rows=[],
            diagnostics=("page.png: premultiplied alpha",),
        )
        self.assertEqual(tab.diagnostics_var.get(), "page.png: premultiplied alpha")
        self.assertEqual(tab.diagnostics_label.winfo_manager(), "grid")
        tab.set_operation_result(
            operation="rebuild",
            counts={"pages": 1, "replaced": 1},
            rows=[],
            diagnostics=("PMA preserved", "warning two", "warning three"),
        )
        self.assertIn("pages=1", tab.summary_var.get())
        self.assertIn("See Log", tab.diagnostics_var.get())
        tab.set_running("compare")
        self.assertIn("Running Compare", tab.run_status_var.get())
        tab.set_error("compare", "invalid target")
        self.assertEqual(tab.summary_var.get(), "Compare failed.")
        self.assertEqual(tab.diagnostics_var.get(), "invalid target")
        tab.set_cancelled("compare")
        self.assertEqual(tab.summary_var.get(), "Atlas operation cancelled.")
        self.assertNotEqual(tab.diagnostics_label.winfo_manager(), "grid")

        rows = [
            (
                f"row-{index}",
                "source.png",
                "2 x 2",
                "modified" if index < 250 else "omitted",
                "needle detail" if index in (10, 300) else "plain",
            )
            for index in range(450)
        ]
        tab.set_rows(rows)
        self.assertEqual(len(tab.tree.get_children()), 200)
        self.assertIsNotNone(tab._render_after_id)
        _pump(root)
        self.assertEqual(len(tab.tree.get_children()), 450)

        tab.filter_var.set("needle")
        self.assertIsNotNone(tab._filter_after_id)
        _pump(root)
        self.assertEqual(len(tab.tree.get_children()), 2)
        tab.filter_var.set("")
        tab.status_filter_var.set(ATLAS_STATUS_FILTERS[2])
        _pump(root)
        self.assertEqual(len(tab.tree.get_children()), 0)
        tab.status_filter_var.set(ATLAS_STATUS_FILTERS[3])
        _pump(root)
        self.assertEqual(len(tab.tree.get_children()), 200)
        self.assertTrue(
            all(tab.tree.set(item, "status") == "omitted" for item in tab.tree.get_children())
        )

    def test_dispose_and_destroy_remove_traces_timers_and_scroll_callbacks(self) -> None:
        _root, tab, _submitted, _inspected, _errors, _tooltips = self._make_tab()
        variables = (
            tab.metadata_var,
            tab.page_var,
            tab.mode_var,
            tab.slice_output_var,
            tab.restore_canvas_var,
            tab.compare_target_var,
            tab.compare_target_page_var,
            tab.rebuild_sprites_var,
            tab.rebuild_output_var,
            tab.filter_var,
            tab.status_filter_var,
        )
        tab._layout_after_id = tab.frame.after(5000, lambda: None)
        tab._filter_after_id = tab.frame.after(5000, lambda: None)
        tab._render_after_id = tab.frame.after(5000, lambda: None)
        cleanup = Mock(wraps=tab.scroll_controller.cleanup)
        with patch.object(tab.scroll_controller, "cleanup", cleanup):
            tab.dispose()
            tab.dispose()
            cleanup.assert_called_once_with()
        self.assertTrue(tab.is_disposed)
        self.assertEqual(tab._trace_bindings, [])
        self.assertIsNone(tab._layout_after_id)
        self.assertIsNone(tab._filter_after_id)
        self.assertIsNone(tab._render_after_id)
        for var in variables:
            self.assertEqual(var.trace_info(), [])
        tab.filter_var.set("ignored after dispose")
        tab.mode_var.set("Rebuild")
        self.assertIsNone(tab._filter_after_id)

        _root2, destroyed, *_rest = self._make_tab()
        destroyed.frame.destroy()
        self.assertTrue(destroyed.is_disposed)
        self.assertEqual(destroyed._trace_bindings, [])
        for var in (
            destroyed.metadata_var,
            destroyed.page_var,
            destroyed.mode_var,
            destroyed.slice_output_var,
            destroyed.restore_canvas_var,
            destroyed.compare_target_var,
            destroyed.compare_target_page_var,
            destroyed.rebuild_sprites_var,
            destroyed.rebuild_output_var,
            destroyed.filter_var,
            destroyed.status_filter_var,
        ):
            self.assertEqual(var.trace_info(), [])

    def test_module_import_boundary_and_language(self) -> None:
        source_path = Path(__file__).resolve().parents[1] / "src" / "ui" / "atlas_tab.py"
        source = source_path.read_text(encoding="utf-8")
        self.assertIsNone(_RAW_JAPANESE.search(source))
        tree = ast.parse(source, filename=str(source_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertTrue(
                        _FORBIDDEN_IMPORTS.isdisjoint(alias.name.split(".")),
                        f"Forbidden import {alias.name!r}",
                    )
            elif isinstance(node, ast.ImportFrom):
                module_parts = (node.module or "").split(".")
                self.assertTrue(
                    _FORBIDDEN_IMPORTS.isdisjoint(module_parts),
                    f"Forbidden from-import {node.module!r}",
                )
                if node.level:
                    self.assertTrue(
                        _FORBIDDEN_IMPORTS.isdisjoint(alias.name for alias in node.names),
                        f"Forbidden relative import from {node.module!r}",
                    )
            elif isinstance(node, ast.Name) and node.id == "TYPE_CHECKING":
                self.fail("TYPE_CHECKING import guards are not allowed in AtlasTab")


class AtlasGuiIntegrationTests(unittest.TestCase):
    def _make_app(self):
        root = _create_root(self)
        tab = AtlasTab(root, on_submit=Mock(), on_inspect=Mock())
        tab.frame.pack(fill="both", expand=True)
        root.update()
        app = object.__new__(KyoukaAssetExplorerApp)
        app.root = root
        app._atlas_tab = tab
        app._closing = False
        app._busy = False
        app._append_log = Mock()
        app.stage_var = tk.StringVar(master=root)
        app.settings = RuntimeSettings()
        app._show_completion_dialog = Mock()
        app._run_in_background = Mock()
        return root, app, tab

    def _start_and_run(self, app, request: AtlasOperationRequest):
        app._dispatch_atlas_operation(request)
        task, = app._run_in_background.call_args.args
        kwargs = app._run_in_background.call_args.kwargs
        self.assertFalse(kwargs["show_log"])
        self.assertFalse(kwargs["pipeline_mode"])
        outcome = task(Mock(), threading.Event())
        kwargs["on_done"](outcome)
        app._run_in_background.reset_mock()
        return outcome

    def test_all_operations_use_runner_and_inspect_updates_view(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root_dir = Path(temp)
            metadata, _page, sprites = _write_atlas(root_dir)
            _root, app, tab = self._make_app()

            inspect = app._dispatch_atlas_inspect
            inspect(AtlasInspectRequest(str(metadata)))
            inspect_task = app._run_in_background.call_args.args[0]
            inspect_kwargs = app._run_in_background.call_args.kwargs
            inspect_outcome = inspect_task(Mock(), threading.Event())
            inspect_kwargs["on_done"](inspect_outcome)
            self.assertIn("2 sprites", tab.summary_var.get())
            self.assertFalse(inspect_kwargs["show_log"])
            self.assertFalse(inspect_kwargs["pipeline_mode"])
            app._run_in_background.reset_mock()

            slice_out = root_dir / "sliced"
            self._start_and_run(
                app,
                AtlasOperationRequest("slice", str(metadata), output_dir=str(slice_out)),
            )
            self.assertTrue((slice_out / "banner.png").is_file())
            self.assertIn("sliced=2", tab.summary_var.get())

            self._start_and_run(
                app,
                AtlasOperationRequest("compare", str(metadata), target_path=str(sprites)),
            )
            self.assertIn("unchanged=0", tab.summary_var.get())

            rebuild_out = root_dir / "gui-rebuilt"
            self._start_and_run(
                app,
                AtlasOperationRequest(
                    "rebuild", str(metadata), sprites_dir=str(sprites), output_dir=str(rebuild_out)
                ),
            )
            self.assertIn("replaced=1", tab.summary_var.get())
            self.assertIn("omitted=1", tab.summary_var.get())

    def test_gui_and_cli_partial_rebuild_counts_and_rgba_match(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root_dir = Path(temp)
            metadata, _page, sprites = _write_atlas(root_dir)
            _root, app, tab = self._make_app()
            settings_before = asdict(app.settings)
            gui_out = root_dir / "gui-output"
            self._start_and_run(
                app,
                AtlasOperationRequest(
                    "rebuild", str(metadata), sprites_dir=str(sprites), output_dir=str(gui_out)
                ),
            )
            cli_out = root_dir / "cli-output"
            stdout = io.StringIO()
            with (
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as raised,
            ):
                cli_main(
                    [
                        "--atlas-rebuild",
                        str(metadata),
                        "--atlas-sprites",
                        str(sprites),
                        "--output",
                        str(cli_out),
                        "--json",
                    ]
                )
            self.assertEqual(raised.exception.code, 0)
            cli_result = json.loads(stdout.getvalue())
            self.assertEqual(
                cli_result["counts"],
                {"pages": 1, "replaced": 1, "supplied_unchanged": 0, "omitted": 1},
            )

            gui_counts = {
                key: int(value)
                for key, value in (
                    part.split("=", 1)
                    for part in tab.summary_var.get().split(" ok · ", 1)[1].split(" · ")
                )
            }
            self.assertEqual(gui_counts, cli_result["counts"])
            with Image.open(gui_out / "source.png") as gui_image, Image.open(
                cli_out / "source.png"
            ) as cli_image:
                gui_rgba = gui_image.convert("RGBA")
                cli_rgba = cli_image.convert("RGBA")
                self.assertEqual(gui_rgba.mode, "RGBA")
                self.assertEqual(cli_rgba.mode, "RGBA")
                self.assertEqual(gui_image.size, cli_image.size)
                self.assertEqual(gui_rgba.tobytes(), cli_rgba.tobytes())
            self.assertEqual(asdict(app.settings), settings_before)
            self.assertFalse((root_dir / "failed_tasks.json").exists())

    def test_cancel_error_recovery_and_stale_callbacks_after_dispose(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root_dir = Path(temp)
            metadata, _page, sprites = _write_atlas(root_dir)
            _root, app, tab = self._make_app()
            request = AtlasOperationRequest(
                "rebuild",
                str(metadata),
                sprites_dir=str(sprites),
                output_dir=str(root_dir / "cancelled"),
            )

            app._dispatch_atlas_operation(request)
            task = app._run_in_background.call_args.args[0]
            callbacks = app._run_in_background.call_args.kwargs
            with patch("src.atlas_utility.rebuild_atlas", side_effect=AtlasCancelled("cancel")):
                outcome = task(Mock(), threading.Event())
            with patch("src.gui.messagebox.showerror") as showerror:
                callbacks["on_done"](outcome)
            showerror.assert_not_called()
            app._show_completion_dialog.assert_not_called()
            self.assertIn("cancelled", tab.run_status_var.get())

            app._run_in_background.reset_mock()
            app._dispatch_atlas_operation(request)
            error_callback = app._run_in_background.call_args.kwargs["on_error"]
            with patch("src.gui.messagebox.showerror") as showerror:
                error_callback(ValueError("bad metadata"))
            showerror.assert_called_once()
            self.assertIn("failed", tab.run_status_var.get())
            app._run_in_background.reset_mock()

            app._dispatch_atlas_operation(request)
            task = app._run_in_background.call_args.args[0]
            done = app._run_in_background.call_args.kwargs["on_done"]
            outcome = task(Mock(), threading.Event())
            tab.dispose()
            prior_status = tab.summary_var.get()
            done(outcome)
            self.assertEqual(tab.summary_var.get(), prior_status)
            app._run_in_background.reset_mock()

            _root2, closing_app, closing_tab = self._make_app()
            closing_request = AtlasOperationRequest(
                "rebuild",
                str(metadata),
                sprites_dir=str(sprites),
                output_dir=str(root_dir / "closing-output"),
            )
            closing_app._dispatch_atlas_operation(closing_request)
            closing_task = closing_app._run_in_background.call_args.args[0]
            closing_done = closing_app._run_in_background.call_args.kwargs["on_done"]
            closing_outcome = closing_task(Mock(), threading.Event())
            closing_app._closing = True
            previous_stage = closing_app.stage_var.get()
            previous_logs = closing_app._append_log.call_count
            closing_done(closing_outcome)
            self.assertEqual(closing_app.stage_var.get(), previous_stage)
            self.assertEqual(closing_app._append_log.call_count, previous_logs)
            self.assertEqual(closing_tab.summary_var.get(), "Inspect an atlas to list its sprites.")

    def test_busy_lock_preserves_navigation_and_restores_control_states(self) -> None:
        root = _create_root(self)
        shell = ttk.Notebook(root)
        shell.pack(fill="both", expand=True)
        converter = ttk.Frame(shell)
        other = ttk.Frame(shell)
        shell.add(converter, text="Converter")
        shell.add(other, text="Other")
        section = ttk.Notebook(converter)
        section.pack(fill="both", expand=True)
        offline = ttk.Frame(section)
        atlas_frame = ttk.Frame(section)
        section.add(offline, text="Offline Files")
        section.add(atlas_frame, text="Atlas")
        submitted = Mock()
        atlas = AtlasTab(atlas_frame, on_submit=submitted, on_inspect=Mock())
        atlas.frame.pack(fill="both", expand=True)
        run = atlas.btn_run
        mode = atlas.mode_combo
        disabled = ttk.Button(atlas_frame, text="Disabled", state="disabled")
        disabled.pack()
        tree = ttk.Treeview(other, columns=("name",), show="headings")
        tree.pack()
        tree.insert("", "end", iid="row", values=("row",))
        tree.selection_set("row")
        cancel = ttk.Button(root, text="Cancel", state="disabled")
        cancel.pack()

        app = object.__new__(KyoukaAssetExplorerApp)
        app.root = root
        app.btn_cancel = cancel
        app._busy_widget_states = []
        atlas.metadata_var.set("meta.json")
        atlas.slice_output_var.set("new-output")
        self.assertTrue(atlas.submit())
        submitted.assert_called_once()
        app._set_busy(True)
        self.assertFalse(atlas.submit())
        submitted.assert_called_once()
        self.assertTrue(run.instate(["disabled"]))
        self.assertTrue(mode.instate(["disabled"]))
        self.assertTrue(disabled.instate(["disabled"]))
        self.assertFalse(section.instate(["disabled"]))
        self.assertFalse(tree.instate(["disabled"]))
        self.assertEqual(tree.selection(), ("row",))
        shell.select(other)
        self.assertEqual(shell.select(), str(other))
        app._set_busy(False)
        self.assertFalse(run.instate(["disabled"]))
        self.assertTrue(mode.instate(["readonly"]))
        self.assertTrue(disabled.instate(["disabled"]))
        self.assertFalse(tree.instate(["disabled"]))
        self.assertEqual(tree.selection(), ("row",))


class AtlasLayoutTests(unittest.TestCase):
    def test_standalone_and_converter_shell_keep_run_visible_at_high_dpi(self) -> None:
        root = _create_root(self)
        original_scaling = root.tk.call("tk", "scaling")
        try:
            root.tk.call("tk", "scaling", 2.0)
            root.geometry("980x680")
            root.deiconify()
            tab = AtlasTab(root, on_submit=Mock(), on_inspect=Mock())
            tab.frame.pack(fill="both", expand=True)
            root.update()
            self._assert_run_inside(tab, root, tab.frame)
            for mode in ATLAS_MODES:
                tab.mode_var.set(mode)
                root.update()
                self._assert_run_inside(tab, root, tab.frame)
            long_path = "C:\\assets\\" + "very-long-directory-" * 24 + "atlas.json"
            tab.metadata_var.set(long_path)
            root.update()
            self.assertLessEqual(tab.content.winfo_width(), tab.canvas.winfo_width())
            self.assertLessEqual(tab.frame.winfo_width(), 980)

            tab.frame.destroy()
            outer = ttk.Notebook(root)
            outer.place(x=10, y=90, width=956, height=331)
            app = object.__new__(KyoukaAssetExplorerApp)
            app.root = root
            app.settings = RuntimeSettings()
            app._explicit_widget_tooltips = {}
            app.notebook = outer
            app._build_tab_local_converter()
            root.update()
            self.assertEqual(
                [app._converter_notebook.tab(item, "text") for item in app._converter_notebook.tabs()],
                ["Offline Files", "Atlas"],
            )
            self.assertEqual(app._converter_notebook.index("current"), 0)
            converter_host = root.nametowidget(outer.tabs()[0])
            self.assertLessEqual(converter_host.winfo_width(), 956)
            self.assertLessEqual(converter_host.winfo_height(), 331)
            local = app._local_converter_tab
            self.assertTrue(local.btn_run.winfo_ismapped())
            self.assertLessEqual(local.btn_run.winfo_rootx() + local.btn_run.winfo_width(),
                                 local.frame.winfo_rootx() + local.frame.winfo_width())
            self.assertGreaterEqual(local.btn_run.winfo_rooty(), converter_host.winfo_rooty())
            self.assertLessEqual(local.btn_run.winfo_rooty() + local.btn_run.winfo_height(),
                                 converter_host.winfo_rooty() + converter_host.winfo_height())

            outer.select(converter_host)
            app._converter_notebook.select(app._atlas_tab.frame)
            root.update()
            atlas = app._atlas_tab
            self.assertEqual((root.winfo_width(), root.winfo_height()), (980, 680))
            self.assertLessEqual(converter_host.winfo_width(), 956)
            self.assertLessEqual(converter_host.winfo_height(), 331)
            for mode in ATLAS_MODES:
                atlas.mode_var.set(mode)
                root.update()
                self._assert_run_inside(atlas, root, converter_host)
                self.assertTrue(atlas.scrollbar.winfo_ismapped())
            atlas.metadata_var.set(long_path)
            atlas.mode_var.set("Rebuild")
            root.update()
            focusable = {str(atlas.metadata_entry)}
            current = atlas.metadata_entry
            for _ in range(60):
                current = current.tk_focusNext()
                if current is atlas.metadata_entry:
                    break
                focusable.add(str(current))
            self.assertIn(str(atlas.rebuild_output_entry), focusable)
            atlas.rebuild_output_entry.focus_set()
            atlas.rebuild_output_entry.event_generate("<FocusIn>")
            root.update()
            self.assertGreater(float(atlas.canvas.yview()[0]), 0.0)
            self.assertLessEqual(atlas.content.winfo_width(), atlas.canvas.winfo_width())
        finally:
            try:
                root.tk.call("tk", "scaling", original_scaling)
            except tk.TclError:
                pass

    def _assert_run_inside(self, tab: AtlasTab, root: tk.Tk, viewport: tk.Misc) -> None:
        self.assertTrue(tab.btn_run.winfo_ismapped())
        self.assertGreater(tab.btn_run.winfo_width(), 1)
        for host in (root, viewport):
            x = tab.btn_run.winfo_rootx() - host.winfo_rootx()
            y = tab.btn_run.winfo_rooty() - host.winfo_rooty()
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + tab.btn_run.winfo_width(), host.winfo_width())
            self.assertLessEqual(y + tab.btn_run.winfo_height(), host.winfo_height())


if __name__ == "__main__":
    unittest.main()
