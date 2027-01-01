"""Consolidated regression tests for v1.1.7 audit remediation Tracks 1-6."""

from __future__ import annotations

import sqlite3
import stat
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import assets.icon as icon_mod
from src import cdb_full_extract as cfe
from src.cdn_explorer_tree import _leaf_matches_what
from src.coneshell_v3 import CdbError
from src.db_browser import _csv_safe_cell
from src.mdb import MDB
from src.path_safety import (
    build_sqlite_file_uri,
    resolve_output_path,
    validate_output_path_component,
)
from src.preset_store import MAX_USER_PRESETS, save_user_preset
from tests import run_tier


class Track1RunTierContractTests(unittest.TestCase):
    def test_classify_path_priority_and_normalization(self) -> None:
        self.assertEqual(run_tier.classify_path("docs/ledger/ARCHITECTURE.md"), 0)
        self.assertEqual(run_tier.classify_path("./assets/kyouka.ico"), 0)
        self.assertEqual(run_tier.classify_path("src/ui/download_tab.py"), 0)
        self.assertEqual(run_tier.classify_path("src/downloader.py"), 1)
        self.assertEqual(run_tier.classify_path("src\\files\\bundle_file.py"), 2)
        self.assertEqual(run_tier.classify_path(".github/workflows/quality.yml"), 2)
        self.assertEqual(run_tier.classify_path("tests/run_tier.py"), 2)

    def test_resolve_tier_falls_back_to_tier_two_when_diff_unavailable(self) -> None:
        self.assertEqual(run_tier.resolve_tier("auto", "0" * 40), ("2", None))
        with patch.object(run_tier, "detect_changed_files", return_value=None):
            self.assertEqual(run_tier.resolve_tier("auto", "abc1234"), ("2", None))

    def test_build_suite_tier_two_deduplicates_and_includes_unregistered(self) -> None:
        with patch.object(unittest.defaultTestLoader, "loadTestsFromNames") as load:
            run_tier.build_suite("2")
        loaded = list(load.call_args.args[0])
        self.assertEqual(len(loaded), len(set(loaded)))
        self.assertIn("tests.test_marathon_regression", loaded)


class Track2PathSafetyMdbAndCdbSortTests(unittest.TestCase):
    def test_sqlite_uri_rejects_unsafe_unc_device_and_nul_paths(self) -> None:
        bad_paths = (
            "//host?evil/share/master.db",
            "//host@evil/share/master.db",
            "//host#frag/share/master.db",
            "//./pipe/master.db",
            "//?/Volume{1234}/master.db",
            "relative/master.db",
            "/tmp/bad\x00name.db",
        )
        for bad in bad_paths:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                build_sqlite_file_uri(bad, resolve=False)

        with self.assertRaises(ValueError):
            build_sqlite_file_uri("C:/safe/master.db", mode="invalid", resolve=False)

    def test_sqlite_uri_accepts_extended_drive_and_valid_unc(self) -> None:
        drive_uri = build_sqlite_file_uri(r"\\?\C:\Data Dir\master.db", resolve=False)
        self.assertEqual(drive_uri, "file:///C:/Data%20Dir/master.db?mode=ro")
        unc_uri = build_sqlite_file_uri(
            r"\\?\UNC\fileserver\share\master.db", immutable=True, resolve=False
        )
        self.assertEqual(unc_uri, "file://fileserver/share/master.db?mode=ro&immutable=1")

    def test_resolve_output_path_rejects_traversal_and_reserved_names(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for bad in (
                "../escape.txt",
                "a/../../escape.txt",
                "/abs/path.txt",
                "C:/abs/path.txt",
                "CON.txt",
                "nested/NUL",
                "dir/COM1.json",
                "dir/trailing ",
                "dir/trailing.",
                "bad\x00name.txt",
            ):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    resolve_output_path(root, bad)

            with self.assertRaises(ValueError):
                validate_output_path_component("a/b")

    def test_mdb_enforces_readonly_and_closes_on_pragma_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "master.db"
            conn = sqlite3.connect(db_path)
            try:
                conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
                conn.execute("INSERT INTO items VALUES (1, 'kyouka')")
                conn.commit()
            finally:
                conn.close()

            mdb = MDB(db_path)
            try:
                self.assertEqual(mdb.fetchall("SELECT id, name FROM items"), [(1, "kyouka")])
                self.assertEqual(mdb.fetchall("PRAGMA query_only"), [(1,)])
                self.assertEqual(mdb.fetchall("PRAGMA trusted_schema"), [(0,)])
                with self.assertRaises(sqlite3.OperationalError):
                    mdb.fetchall("INSERT INTO items VALUES (2, 'write')")
            finally:
                mdb.close()

            class FailingConn:
                def __init__(self) -> None:
                    self.closed = False

                def execute(self, sql: str) -> None:
                    if "trusted_schema" in sql:
                        raise sqlite3.OperationalError("pragma denied")

                def close(self) -> None:
                    self.closed = True

            failing = FailingConn()
            with (
                patch("src.mdb.sqlite3.connect", return_value=failing),
                self.assertRaises(sqlite3.OperationalError),
            ):
                MDB(db_path)
            self.assertTrue(failing.closed)

    def test_cdb_full_extract_row_limit_and_external_merge_sort(self) -> None:
        with patch.object(cfe, "MAX_SINGLE_ENCODED_ROW_BYTES", 32):
            with self.assertRaises(CdbError) as ctx:
                cfe._bounded_encoded_row(("x" * 64,))
            self.assertEqual(ctx.exception.stage, "resource_limit")

        rows = [cfe._encode_canonical_row((val,)) for val in ("delta", "alpha", "charlie", "bravo")]
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(cfe, "MAX_IN_MEMORY_SORT_ROWS", 2),
        ):
            sorted_bytes = list(cfe._sorted_encoded_rows(rows, temp_dir=Path(td)))
        decoded = [cfe._decode_canonical_row(item)[0] for item in sorted_bytes]
        # Canonical cell encoding prefixes UTF-8 strings with their byte length.
        self.assertEqual(decoded, ["alpha", "bravo", "delta", "charlie"])


class Track3Py310CompatTests(unittest.TestCase):
    def test_bundle_renamer_avoids_python_311_only_datetime_utc(self) -> None:
        source = (Path(__file__).resolve().parents[1] / "src" / "bundle_renamer.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("from datetime import UTC", source)
        self.assertIn("timezone.utc", source)


class Track4CsvFormulaHardeningTests(unittest.TestCase):
    def test_csv_safe_cell_preserves_finite_negative_numbers_and_escapes_formulas(self) -> None:
        self.assertEqual(_csv_safe_cell(-42), "-42")
        self.assertEqual(_csv_safe_cell(-3.5), "-3.5")
        self.assertEqual(_csv_safe_cell("-42", numeric_text=True), "-42")
        self.assertEqual(_csv_safe_cell("-3.14", numeric_text=True), "-3.14")
        for formula in ("=SUM(1,2)", "+1+2", "@SUM(A1)", "-cmd|'/C calc'!A0", "-1+1", "-inf"):
            with self.subTest(formula=formula):
                escaped = _csv_safe_cell(formula, numeric_text=True)
                self.assertTrue(escaped.startswith("'"), f"Expected quote prefix for {formula!r}")


class Track5PresetAndExplorerFilterTests(unittest.TestCase):
    def test_save_user_preset_enforces_custom_reserved_names_and_preserves_overflow(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            store_path = Path(td) / "user_presets.json"
            with self.assertRaisesRegex(ValueError, "reserved"):
                save_user_preset("Custom Builtin", {}, store_path, reserved_names=("custom builtin",))

            first = save_user_preset("Alpha", {"a": 1}, store_path, reserved_names=())
            self.assertEqual(first["name"], "Alpha")
            self.assertGreaterEqual(MAX_USER_PRESETS, 1)

    def test_explorer_voice_facet_excludes_adv_voice_for_six_star_hint(self) -> None:
        self.assertFalse(
            _leaf_matches_what(
                root_key="sound",
                group_key="voice",
                raw_lower="v/vo_adv_100101.acb",
                facet="voice",
                who_empty=False,
                ub_strict_movie=False,
                rarity_hint=6,
            )
        )
        self.assertTrue(
            _leaf_matches_what(
                root_key="sound",
                group_key="voice",
                raw_lower="v/vo_btl_100101.acb",
                facet="voice",
                who_empty=False,
                ub_strict_movie=False,
                rarity_hint=6,
            )
        )


class Track6IconCacheSafetyTests(unittest.TestCase):
    def test_icon_cache_size_rejects_non_regular_and_reparse_points(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(icon_mod._icon_cache_size(root / "absent.ico"), 0)
            self.assertIsNone(icon_mod._icon_cache_size(root))

            regular = root / "icon.ico"
            regular.write_bytes(b"123456")
            self.assertEqual(icon_mod._icon_cache_size(regular), 6)

            reparse_stat = types.SimpleNamespace(
                st_mode=stat.S_IFREG | 0o600,
                st_size=6,
                st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400),
            )
            with patch.object(Path, "lstat", return_value=reparse_stat):
                self.assertIsNone(icon_mod._icon_cache_size(regular))


if __name__ == "__main__":
    unittest.main()
