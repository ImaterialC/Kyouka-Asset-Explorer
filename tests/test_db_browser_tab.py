"""Focused tests for DbBrowserTab GUI component (M-01)."""

from __future__ import annotations

import ast
import tkinter as tk
import unittest
from pathlib import Path

from src.ui.db_browser_tab import DbBrowserTab

REPO_ROOT = Path(__file__).resolve().parents[1]
TAB_PATH = REPO_ROOT / "src" / "ui" / "db_browser_tab.py"
JP_PATTERN = r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f\uff66-\uff9d]"


class DbBrowserTabTests(unittest.TestCase):
    def test_module_has_no_raw_japanese_and_stays_light(self) -> None:
        source = TAB_PATH.read_text(encoding="utf-8")
        self.assertNotRegex(source, JP_PATTERN)
        forbidden = {"gui", "config", "dataminer", "UnityPy"}
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = [alias.name for alias in node.names]
                if isinstance(node, ast.ImportFrom):
                    modules.append(node.module or "")
                for mod in modules:
                    self.assertNotIn(mod.split(".")[0], forbidden)

    def test_real_tk_tab_constructs_and_disposes_cleanly(self) -> None:
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk unavailable: {exc}")
        root.withdraw()
        try:
            root.tk.call("tk", "scaling", 2.0)
            frame = tk.Frame(root, width=956, height=331)
            frame.pack_propagate(False)
            frame.pack(fill="both", expand=False)
            tab = DbBrowserTab(
                frame,
                on_refresh_overview=lambda: None,
                on_query_table=lambda req: None,
                on_load_schema=lambda name: None,
                on_find_references=lambda t, c, v: None,
                on_global_search=lambda q: None,
                on_run_sql=lambda req: None,
                on_load_character=lambda req: None,
                on_export_table_csv=lambda req: None,
                on_export_sql_csv=lambda req: None,
                on_export_unit_jsonl=lambda uid: None,
            )
            tab.set_db_available(False)
            tab.set_db_available(True)
            root.update_idletasks()
            root.update()
            tab.dispose()
            tab.dispose()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
