"""Focused tests for read-only Master DB browser backend (M-01)."""

from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from src.db_browser import (
    DbBrowserCancelled,
    DbBrowserQueryError,
    build_character_map,
    execute_readonly_sql,
    export_rows_to_csv,
    export_table_query_to_csv,
    find_value_references,
    get_table_schema,
    global_search_tables,
    inspect_database_overview,
    parse_column_filter_text,
    query_table_page,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _build_synth_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE unit_data (
            unit_id INTEGER PRIMARY KEY,
            unit_name TEXT,
            kana TEXT,
            comment TEXT,
            profile TEXT,
            empty_col TEXT
        );
        CREATE TABLE unit_comments (
            id INTEGER PRIMARY KEY,
            unit_id INTEGER,
            comment_type INTEGER,
            description TEXT
        );
        CREATE TABLE room_unit_comment (
            unit_id INTEGER,
            id INTEGER,
            description TEXT,
            PRIMARY KEY (unit_id, id)
        );
        CREATE TABLE unit_skill_data (
            unit_id INTEGER PRIMARY KEY,
            union_burst INTEGER
        );
        CREATE TABLE unit_skill_data_rf (
            id INTEGER PRIMARY KEY,
            skill_id INTEGER,
            rf_skill_id INTEGER,
            min_lv INTEGER,
            max_lv INTEGER
        );
        CREATE TABLE unit_profile_display_override (
            unit_id INTEGER PRIMARY KEY,
            age TEXT,
            height TEXT
        );
        CREATE TABLE skill_data (
            skill_id INTEGER PRIMARY KEY,
            name TEXT,
            description TEXT,
            action_1 INTEGER
        );
        CREATE TABLE skill_action (
            action_id INTEGER PRIMARY KEY,
            description TEXT
        );
        """
    )
    conn.execute(
        "INSERT INTO unit_data VALUES (?, ?, ?, ?, ?, ?)",
        (103601, "\u30ad\u30e7\u30a6\u30ab", "\u304d\u3087\u3046\u304b", "\u3053\u3093\u306b\u3061\u306f", "\u9b54\u6cd5\u4f7f\u3044", None),
    )
    conn.execute(
        "INSERT INTO unit_data VALUES (?, ?, ?, ?, ?, ?)",
        (103701, "\u30df\u30df", "\u307f\u307f", "\u3046\u3055\u304e", "\u30ea\u30c8\u30eb\u30ea\u30ea\u30ab\u30eb", None),
    )
    conn.execute(
        "INSERT INTO unit_comments VALUES (?, ?, ?, ?)",
        (1, 103601, 1, "\u30b5\u30f3\u30d7\u30eb"),
    )
    conn.execute(
        "INSERT INTO room_unit_comment VALUES (?, ?, ?)",
        (103601, 1, "\u30eb\u30fc\u30e0"),
    )
    conn.execute("INSERT INTO unit_skill_data VALUES (?, ?)", (103601, 1036001))
    conn.execute(
        "INSERT INTO unit_skill_data_rf VALUES (?, ?, ?, ?, ?)",
        (1, 1036001, 1036002, 1, 999),
    )
    conn.execute(
        "INSERT INTO unit_profile_display_override VALUES (?, ?, ?)",
        (103601, "8", "134"),
    )
    conn.execute(
        "INSERT INTO skill_data VALUES (?, ?, ?, ?)",
        (1036001, "\u30b3\u30b9\u30e2\u30d6\u30eb\u30fc", "\u9b54\u6cd5\u30c0\u30e1\u30fc\u30b8", 103600101),
    )
    conn.execute(
        "INSERT INTO skill_data VALUES (?, ?, ?, ?)",
        (1036002, "\u30b3\u30b9\u30e2\u30d6\u30eb\u30fc+", "\u5f37\u5316\u9b54\u6cd5", 103600101),
    )
    conn.execute(
        "INSERT INTO skill_action VALUES (?, ?)",
        (103600101, "\u6575\u5358\u4f53\u306b\u30c0\u30e1\u30fc\u30b8"),
    )
    conn.commit()
    conn.close()


class DbBrowserBackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.db_path = Path(self._td.name) / "master.db"
        _build_synth_db(self.db_path)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_overview_schema_and_paging(self) -> None:
        overview = inspect_database_overview(self.db_path)
        table_names = [t.name for t in overview.tables]
        self.assertIn("unit_data", table_names)
        self.assertIn("room_unit_comment", table_names)

        schema = get_table_schema(self.db_path, "unit_data")
        self.assertEqual([c.name for c in schema.columns][:2], ["unit_id", "unit_name"])

        page = query_table_page(
            self.db_path,
            "unit_data",
            page=0,
            page_size=1,
            hide_empty_cols=True,
        )
        self.assertEqual(page.total_rows, 2)
        self.assertEqual(len(page.rows), 1)
        self.assertNotIn("empty_col", page.visible_columns)

    def test_readonly_sql_security_and_multi_statement_rejection(self) -> None:
        before_sha = _sha256(self.db_path)

        ok = execute_readonly_sql(self.db_path, "SELECT COUNT(*) FROM unit_data")
        self.assertEqual(ok.rows, (("2",),))

        pragma_ok = execute_readonly_sql(self.db_path, "PRAGMA table_info(unit_data)")
        self.assertGreater(len(pragma_ok.rows), 0)

        for bad_sql in (
            "INSERT INTO unit_data (unit_id, unit_name) VALUES (999999, 'bad')",
            "UPDATE unit_data SET unit_name='bad'",
            "DELETE FROM unit_data",
            "CREATE TABLE evil (x INTEGER)",
            "DROP TABLE unit_data",
            "ATTACH DATABASE ':memory:' AS other",
            "VACUUM",
            "PRAGMA journal_mode=WAL",
            "SELECT load_extension('x')",
            "SELECT 1; SELECT 2",
        ):
            with self.subTest(sql=bad_sql), self.assertRaises(DbBrowserQueryError):
                execute_readonly_sql(self.db_path, bad_sql)

        self.assertEqual(_sha256(self.db_path), before_sha)

    def test_cancel_event_and_tick_timeout(self) -> None:
        cancelled = threading.Event()
        cancelled.set()
        with self.assertRaises(DbBrowserCancelled):
            execute_readonly_sql(
                self.db_path,
                "SELECT * FROM unit_data",
                cancel_event=cancelled,
            )

        with self.assertRaises(TimeoutError):
            execute_readonly_sql(
                self.db_path,
                "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM cnt WHERE x < 500000) SELECT COUNT(*) FROM cnt",
                max_ticks=1,
            )

    def test_parse_column_filter_text_and_table_csv_export(self) -> None:
        clauses = parse_column_filter_text("unit_id>=103601; unit_id<=103701; empty_col=null")
        self.assertEqual(len(clauses), 3)

        out_csv = Path(self._td.name) / "table_export.csv"
        count = export_table_query_to_csv(
            self.db_path,
            "unit_data",
            out_csv,
            column_filters="unit_id>=103601; unit_id<=103701; empty_col=null",
            overwrite=True,
        )
        self.assertEqual(count, 2)
        self.assertIn("103601", out_csv.read_text(encoding="utf-8-sig"))

    def test_references_global_search_and_character_map(self) -> None:
        refs = find_value_references(self.db_path, "unit_id", "103601")
        self.assertTrue(any(r.table_name == "unit_comments" for r in refs))

        hits = global_search_tables(self.db_path, "\u30ad\u30e7\u30a6\u30ab")
        self.assertTrue(any(h.table_name == "unit_data" for h in hits))

        cmap = build_character_map(self.db_path, 103601)
        self.assertEqual(cmap.unit_id, 103601)
        self.assertEqual(cmap.next_unit_id, 103701)
        self.assertIsNone(cmap.prev_unit_id)

    def test_csv_export_formula_hardening_and_no_clobber(self) -> None:
        out_csv = Path(self._td.name) / "export.csv"
        export_rows_to_csv(
            out_csv,
            columns=("a", "b"),
            rows=(("=SUM(1,2)", "safe"),),
            overwrite=False,
        )
        text = out_csv.read_text(encoding="utf-8-sig")
        self.assertIn("'=SUM(1,2)", text)
        with self.assertRaises(FileExistsError):
            export_rows_to_csv(
                out_csv,
                columns=("a", "b"),
                rows=(("x", "y"),),
                overwrite=False,
            )


if __name__ == "__main__":
    unittest.main()
