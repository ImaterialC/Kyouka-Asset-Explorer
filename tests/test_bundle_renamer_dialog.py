"""Focused tests for BundleRenamerDialog (Wishlist PR B)."""

from __future__ import annotations

import ast
import tkinter as tk
import unittest
from pathlib import Path

from src.ui.bundle_renamer_dialog import (
    BundleRenameDialogRequest,
    BundleRenamerDialog,
    BundleRenameRow,
    BundleRevertDialogRequest,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DIALOG_PATH = REPO_ROOT / "src" / "ui" / "bundle_renamer_dialog.py"
JP_PATTERN = r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f\uff66-\uff9d]"


def _sample_row(status: str = "planned") -> BundleRenameRow:
    return (
        status,
        "assetbundle",
        "old_bundle.unity3d",
        "new_bundle.unity3d",
        "ok",
    )


class BundleRenamerDialogTests(unittest.TestCase):
    def _create_root(self) -> tk.Tk:
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk unavailable: {exc}")
        root.withdraw()
        return root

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

    def test_preview_execution_cancel_error_and_confirm_gates(self) -> None:
        root = self._create_root()
        try:
            root.tk.call("tk", "scaling", 2.0)
            rename_reqs: list[BundleRenameDialogRequest] = []
            revert_reqs: list[BundleRevertDialogRequest] = []
            invalidations: list[bool] = []
            closed: list[bool] = []
            confirm_answer = [False]

            dlg = BundleRenamerDialog(
                root,
                on_rename=rename_reqs.append,
                on_revert=revert_reqs.append,
                on_invalidate=lambda: invalidations.append(True),
                on_closed=lambda: closed.append(True),
                on_cancel=lambda: None,
                root_dir="D:/tmp_bundles",
                confirm_action=lambda _title, _msg: confirm_answer[0],
            )
            root.deiconify()
            root.update()
            dlg.win.deiconify()
            dlg.win.geometry("980x680")
            dlg.win.update_idletasks()
            dlg.win.update()

            # Pinned action buttons are mapped and unclipped inside dialog bounds
            win_w = dlg.win.winfo_width()
            win_h = dlg.win.winfo_height()
            for btn in (dlg.btn_cancel, dlg.btn_apply_rename, dlg.btn_apply_revert, dlg.btn_close):
                self.assertEqual(btn.winfo_manager(), "grid")
                bx = btn.winfo_rootx() - dlg.win.winfo_rootx()
                by = btn.winfo_rooty() - dlg.win.winfo_rooty()
                self.assertGreaterEqual(bx, 0)
                self.assertGreaterEqual(by, 0)
                self.assertLessEqual(bx + btn.winfo_width(), win_w + 4)
                self.assertLessEqual(by + btn.winfo_height(), win_h + 4)

            # Empty actionable preview keeps Apply/Revert disabled
            dlg.set_preview_result(
                action="rename",
                root_dir="D:/tmp_bundles",
                mode=dlg.current_mode(),
                actionable_count=0,
                skipped_count=1,
                summary="0 actionable, 1 skipped",
                rows=(_sample_row("skipped"),),
                diagnostics=("No matching bundles",),
            )
            self.assertEqual(str(dlg.btn_apply_rename.cget("state")), "disabled")
            self.assertEqual(str(dlg.btn_apply_revert.cget("state")), "disabled")

            # Actionable rename preview enables Apply Renames
            dlg.set_preview_result(
                action="rename",
                root_dir="D:/tmp_bundles",
                mode=dlg.current_mode(),
                actionable_count=2,
                summary="2 ready",
                rows=(_sample_row("planned"),),
            )
            self.assertEqual(str(dlg.btn_apply_rename.cget("state")), "normal")
            self.assertEqual(str(dlg.btn_apply_revert.cget("state")), "disabled")

            # Declining confirmation performs zero dispatch
            confirm_answer[0] = False
            dlg.btn_apply_rename.invoke()
            self.assertEqual(rename_reqs, [])

            # Accepting confirmation dispatches apply=True
            confirm_answer[0] = True
            dlg.btn_apply_rename.invoke()
            self.assertEqual(len(rename_reqs), 1)
            self.assertTrue(rename_reqs[0].apply)

            # Revert preview enables Apply Revert only with batch_id
            dlg.set_preview_result(
                action="revert",
                root_dir="D:/tmp_bundles",
                mode=dlg.current_mode(),
                actionable_count=1,
                batch_id="batch-1",
                summary="1 revert ready",
                rows=(_sample_row("planned"),),
            )
            self.assertEqual(str(dlg.btn_apply_revert.cget("state")), "normal")

            # Pure-string edit invalidates preview and disables Apply/Revert
            dlg.root_var.set("D:/other_bundles")
            dlg.win.update_idletasks()
            self.assertTrue(invalidations)
            self.assertEqual(str(dlg.btn_apply_rename.cget("state")), "disabled")
            self.assertEqual(str(dlg.btn_apply_revert.cget("state")), "disabled")

            # Execution, cancelled, and error states update cleanly
            dlg.set_execution_result(summary="Done", rows=(_sample_row("renamed"),))
            self.assertEqual(str(dlg.btn_apply_rename.cget("state")), "disabled")
            dlg.set_cancelled(summary="Cancelled", rows=())
            self.assertEqual(str(dlg.btn_apply_rename.cget("state")), "disabled")
            dlg.set_error("Boom")
            self.assertEqual(str(dlg.btn_apply_rename.cget("state")), "disabled")

            # App busy gating disables controls cleanly
            dlg.set_app_busy(True)
            self.assertEqual(str(dlg.btn_preview_rename.cget("state")), "disabled")
            dlg.set_app_busy(False)

            # Idempotent dispose clears traces and invokes on_closed once
            dlg.dispose()
            dlg.dispose()
            self.assertEqual(dlg.root_var.trace_info(), [])
            self.assertEqual(len(closed), 1)
        finally:
            root.destroy()

    def test_escape_closes_dialog_without_dispatch(self) -> None:
        root = self._create_root()
        try:
            closed: list[bool] = []
            rename_reqs: list[BundleRenameDialogRequest] = []
            revert_reqs: list[BundleRevertDialogRequest] = []
            dlg = BundleRenamerDialog(
                root,
                on_rename=rename_reqs.append,
                on_revert=revert_reqs.append,
                on_invalidate=lambda: None,
                on_closed=lambda: closed.append(True),
                on_cancel=lambda: None,
                root_dir=".",
            )
            root.deiconify()
            root.update()
            dlg.win.deiconify()
            dlg.win.update()
            dlg.win.focus_force()
            dlg.win.event_generate("<Escape>")
            dlg.win.update()
            self.assertFalse(dlg.win.winfo_exists())
            self.assertEqual(closed, [True])
            self.assertEqual(rename_reqs, [])
            self.assertEqual(revert_reqs, [])
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
