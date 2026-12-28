"""Focused tests for DbBrowserTab GUI component (M-01)."""

from __future__ import annotations

import ast
import tkinter as tk
import unittest
from pathlib import Path

from src.db_browser import (
    CharacterMapResult,
    CharacterMapSection,
    DbOverview,
    SqlQueryResult,
    TablePageResult,
    TableSummary,
)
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

    def test_real_tk_tab_states_aux_windows_and_viewport_layout(self) -> None:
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

            overview = DbOverview(
                db_path=Path("master.db"),
                size_bytes=2048,
                table_count=1,
                total_rows=2,
                empty_tables=0,
                tables=(TableSummary(name="unit_data", row_count=2, column_count=2),),
            )
            tab.set_overview(overview)

            page = TablePageResult(
                table_name="unit_data",
                columns=("unit_id", "unit_name"),
                visible_columns=("unit_id", "unit_name"),
                visible_indices=(0, 1),
                rows=(("103601", "Kyouka"),),
                full_rows=(("103601", "Kyouka"),),
                page=0,
                page_size=100,
                total_rows=1,
                page_count=1,
                hidden_empty_columns=0,
            )
            tab.set_table_page(page)

            # Duplicate / aggregate column aliases render cleanly via synthetic IDs
            sql_res = SqlQueryResult(
                columns=("COUNT(*)", "COUNT(*)"),
                rows=(("2", "2"),),
                row_count=1,
                truncated=False,
                elapsed_ms=0.5,
            )
            tab.set_sql_result(sql_res, executed_sql="SELECT COUNT(*), COUNT(*) FROM unit_data")

            cmap = CharacterMapResult(
                unit_id=103601,
                unit_name="Kyouka",
                unit_name_jp="\u30ad\u30e7\u30a6\u30ab",
                sections=(
                    CharacterMapSection(
                        title="Profile",
                        source_table="unit_data",
                        columns=("field", "value"),
                        rows=(("unit_name", "Kyouka"),),
                    ),
                ),
                related_tables=(),
                warnings=(),
                prev_unit_id=None,
                next_unit_id=103701,
            )
            tab.set_character_map(cmap)

            # Aux popup opens and closes cleanly
            tab.open_quick_find()
            root.update_idletasks()
            tab.close_aux_windows()

            root.deiconify()
            root.update()
            root.update_idletasks()
            tab.frame.pack(fill="both", expand=True)
            root.update_idletasks()
            root.update()
            self.assertTrue(tab.frame.winfo_ismapped())
            tab.dispose()
            tab.dispose()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
