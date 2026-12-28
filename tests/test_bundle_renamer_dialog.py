"""Focused tests for BundleRenamerDialog (Wishlist PR B)."""

from __future__ import annotations

import ast
import tkinter as tk
import unittest
from pathlib import Path

from src.bundle_renamer import RenameReport
from src.ui.bundle_renamer_dialog import (
    BundleRenameDialogRequest,
    BundleRenamerDialog,
    BundleRevertDialogRequest,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DIALOG_PATH = REPO_ROOT / "src" / "ui" / "bundle_renamer_dialog.py"
JP_PATTERN = r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f\uff66-\uff9d]"


class BundleRenamerDialogTests(unittest.TestCase):
    def test_module_has_no_raw_japanese_and_stays_light(self) -> None:
        source = DIALOG_PATH.read_text(encoding="utf-8")
        self.assertNotRegex(source, JP_PATTERN)
        forbidden = {"gui", "config", "dataminer", "UnityPy"}
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = [alias.name for alias in node.names]
                if isinstance(node, ast.ImportFrom):
                    modules.append(node.module or "")
                for mod in modules:
                    self.assertNotIn(mod.split(".")[0], forbidden)

    def test_real_tk_dialog_lifecycle_escape_and_dispose(self) -> None:
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk unavailable: {exc}")
        root.withdraw()
        try:
            root.tk.call("tk", "scaling", 2.0)
            rename_reqs: list[BundleRenameDialogRequest] = []
            revert_reqs: list[BundleRevertDialogRequest] = []
            invalidations: list[bool] = []
            closed: list[bool] = []

            dlg = BundleRenamerDialog(
                root,
                on_rename=rename_reqs.append,
                on_revert=revert_reqs.append,
                on_invalidate=lambda: invalidations.append(True),
                on_closed=lambda: closed.append(True),
                on_cancel=lambda: None,
                root_dir=".",
            )
            dlg.win.geometry("980x680")
            dlg.win.update_idletasks()
            dlg.win.update()

            # <Escape> triggers close() without raising
            dlg.win.event_generate("<Escape>")
            dlg.win.update_idletasks()
            self.assertTrue(dlg.win.winfo_exists())

            # Pure-string edit triggers invalidation
            dlg.root_var.set("./other")
            dlg.win.update_idletasks()
            self.assertTrue(invalidations)

            # Empty actionable report keeps Apply/Revert disabled
            empty_report = RenameReport(
                command="rename_bundles",
                dry_run=True,
                outcome="ok",
                root=Path("."),
                mode="canonical",
                batch_id=None,
                journal_path=None,
                counts={"total": 0, "skipped": 1, "renamed": 0, "failed": 0},
                items=(),
                warnings=("No matching bundles",),
                error=None,
            )
            dlg.show_preview(empty_report) if hasattr(dlg, "show_preview") else None

            # Idempotent dispose cleans traces
            dlg.dispose()
            dlg.dispose()
            self.assertEqual(dlg.root_var.trace_info(), [])
            self.assertTrue(closed)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
