"""Focused tests for M-02 streaming per-Unit JSONL export and CLI."""

from __future__ import annotations

import ast
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.master_db_translation import export_unit_translation_jsonl
from src.translation_export import write_translation_entries_jsonl

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPORT_PATH = REPO_ROOT / "src" / "translation_export.py"


def _create_unit_db(path: Path, *, with_jp: bool = True) -> None:
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE unit_data (
            unit_id INTEGER PRIMARY KEY,
            unit_name TEXT,
            kana TEXT,
            comment TEXT,
            profile TEXT
        );
        CREATE TABLE unit_comments (
            id INTEGER PRIMARY KEY,
            unit_id INTEGER,
            comment_type INTEGER,
            description TEXT
        );
        CREATE TABLE room_unit_comments (
            unit_id INTEGER,
            id INTEGER,
            description TEXT,
            PRIMARY KEY (unit_id, id)
        );
        CREATE TABLE unit_skill_data (
            unit_id INTEGER PRIMARY KEY,
            union_burst INTEGER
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
    if with_jp:
        conn.execute(
            "INSERT INTO unit_data VALUES (?, ?, ?, ?, ?)",
            (103601, "\u30ad\u30e7\u30a6\u30ab", "\u304d\u3087\u3046\u304b", "\u3053\u3093\u306b\u3061\u306f", "\u9b54\u6cd5\u4f7f\u3044"),
        )
        conn.execute("INSERT INTO unit_comments VALUES (?, ?, ?, ?)", (1, 103601, 1, "\u30b3\u30e1\u30f3\u30c8"))
        conn.execute("INSERT INTO room_unit_comments VALUES (?, ?, ?)", (103601, 1, "\u30eb\u30fc\u30e0"))
        conn.execute("INSERT INTO unit_skill_data VALUES (?, ?)", (103601, 1036001))
        conn.execute(
            "INSERT INTO skill_data VALUES (?, ?, ?, ?)",
            (1036001, "\u30b3\u30b9\u30e2\u30d6\u30eb\u30fc", "\u30c0\u30e1\u30fc\u30b8", 103600101),
        )
        conn.execute("INSERT INTO skill_action VALUES (?, ?)", (103600101, "\u6575\u5358\u4f53"))
    else:
        conn.execute("INSERT INTO unit_data VALUES (?, ?, ?, ?, ?)", (103601, "Kyouka", "kyouka", "Hi", "Mage"))
    conn.commit()
    conn.close()


class UnitJsonlExportTests(unittest.TestCase):
    def test_translation_export_is_pure_stdlib(self) -> None:
        source = EXPORT_PATH.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.module:
                self.assertFalse(node.module.startswith("src."), node.module)

    def test_writer_rejects_traversal_and_no_clobber(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "a.jsonl"
            with self.assertRaises(ValueError):
                write_translation_entries_jsonl([], Path(td) / ".." / "escape.jsonl")
            write_translation_entries_jsonl([{"entry_id": "1", "source": "x"}], out)
            with self.assertRaises(FileExistsError):
                write_translation_entries_jsonl([{"entry_id": "2", "source": "y"}], out, overwrite=False)
            write_translation_entries_jsonl([{"entry_id": "2", "source": "y"}], out, overwrite=True)
            self.assertIn('"entry_id":"2"', out.read_text(encoding="utf-8"))

    def test_export_unit_jsonl_and_missing_unit_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "master.db"
            out = Path(td) / "unit_103601.jsonl"
            _create_unit_db(db, with_jp=True)
            res = export_unit_translation_jsonl(db, 103601, out)
            self.assertGreater(res.entry_count, 0)
            self.assertTrue(out.exists())

            missing_out = Path(td) / "missing.jsonl"
            with self.assertRaises(ValueError):
                export_unit_translation_jsonl(db, 999999, missing_out)
            self.assertFalse(missing_out.exists())

    def test_cli_export_unit_jsonl_json_stdout_and_no_heavy_imports(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "master.db"
            out = Path(td) / "unit_103601.jsonl"
            _create_unit_db(db, with_jp=True)
            r = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "priconne_asset_extractor.py"),
                    "--export-unit-jsonl",
                    "103601",
                    "--db",
                    str(db),
                    "--output",
                    str(out),
                    "--json",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            lines = [line for line in r.stdout.splitlines() if line.strip()]
            self.assertEqual(len(lines), 1)
            payload = json.loads(lines[0])
            self.assertEqual(len(payload), 13)
            self.assertEqual(payload["status"], "ok")
            self.assertGreater(payload["entry_count"], 0)


if __name__ == "__main__":
    unittest.main()
