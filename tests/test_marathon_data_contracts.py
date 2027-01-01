import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.config import RuntimeSettings
from src.cysp2skel import Cysp2Skel
from src.master_db_translation import _build_record_key
from src.preset_store import MAX_USER_PRESETS, save_user_preset
from src.retry_planner import build_retry_target
from tests import run_tier


class TierResolutionTests(unittest.TestCase):
    def test_quality_inputs_and_unknown_base_use_tier_two(self):
        for path in (
            ".github/workflows/quality.yml",
            "requirements.txt",
            "src/story_deserializer.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(run_tier.classify_path(path), 2)
        self.assertEqual(run_tier.resolve_tier("auto", "0" * 40), ("2", None))

    def test_unregistered_module_is_discoverable(self):
        name = "tests.test_marathon_public_api_cli"
        self.assertIn(name, run_tier.discover_test_modules())
        with patch.object(unittest.defaultTestLoader, "loadTestsFromNames") as load:
            run_tier.build_suite("2")
        self.assertIn(name, load.call_args.args[0])


class RetryPathTests(unittest.TestCase):
    def test_media_retry_uses_canonical_storage_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for kind, raw, expected in (
                ("sound", "v/voice.awb", "v/awb/voice.awb"),
                ("sound", "v/awb/voice.awb", "v/awb/voice.awb"),
                ("movie", "m/movie.usm", "m/usm/movie.usm"),
                ("movie", "m/usm/movie.usm", "m/usm/movie.usm"),
            ):
                with self.subTest(kind=kind, raw=raw):
                    actual_kind, item = build_retry_target(
                        {"kind": kind, "raw_path": raw},
                        base_dir=base,
                        fallback_version=123,
                    )
                    self.assertEqual(actual_kind, kind)
                    self.assertEqual(item.path.relative_to(base).as_posix(), expected)


class SettingsTests(unittest.TestCase):
    def test_integer_fields_fall_back_independently(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            path.write_text(json.dumps({
                "max_workers": "7", "max_retries": 1.5,
                "connect_timeout": True, "read_timeout": "23",
            }), encoding="utf-8")
            settings = RuntimeSettings.load(path)
            defaults = RuntimeSettings()
            self.assertEqual(settings.max_workers, 7)
            self.assertEqual(settings.max_retries, defaults.max_retries)
            self.assertEqual(settings.connect_timeout, defaults.connect_timeout)
            self.assertEqual(settings.read_timeout, 23)


class SkeletonCacheTests(unittest.TestCase):
    def test_unit_data_is_cached_per_instance(self):
        first = Cysp2Skel(".", object())
        second = Cysp2Skel(".", object())
        with patch.object(Cysp2Skel, "get_unit_data", side_effect=[{"1": {}}, {"2": {}}]) as load:
            self.assertEqual(first.unit_data, {"1": {}})
            self.assertIs(first.unit_data, first.unit_data)
            self.assertEqual(second.unit_data, {"2": {}})
            self.assertEqual(load.call_count, 2)


class RecordKeyTests(unittest.TestCase):
    def test_composite_keys_preserve_types_and_null_row_identity(self):
        cols = ("a", "b")
        self.assertEqual(_build_record_key(cols, {"a": 1, "b": 2}), "a=1,b=2")
        keys = {
            _build_record_key(cols, {"a": 1, "b": value})
            for value in (1, "1", b"1", b"2", None)
        }
        self.assertEqual(len(keys), 5)
        self.assertNotEqual(
            _build_record_key(cols, {"a": 1, "b": None}, rowid=7),
            _build_record_key(cols, {"a": 1, "b": None}, rowid=8),
        )


class PresetRetentionTests(unittest.TestCase):
    def test_builtin_names_and_overflow_survive_updates(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "presets.json"
            with self.assertRaisesRegex(ValueError, "reserved"):
                save_user_preset("unit cg", {}, path)
            first = save_user_preset("Preset 0", {}, path)
            rows = [dict(first, id=f"id-{i}", name=f"Preset {i}") for i in range(MAX_USER_PRESETS + 1)]
            path.write_text(json.dumps(rows), encoding="utf-8")
            save_user_preset("Updated", {}, path, preset_id="id-0")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved[0]["name"], "Updated")
            self.assertEqual(saved[1:], rows[1:])
            with self.assertRaisesRegex(ValueError, "up to"):
                save_user_preset("One more", {}, path)


if __name__ == "__main__":
    unittest.main()
