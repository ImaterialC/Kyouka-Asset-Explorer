import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicApiTests(unittest.TestCase):
    def test_transitive_ui_imports_remain_lightweight(self):
        code = (
            "import sys, src.ui.download_tab, src.ui.atlas_tab; "
            "bad = [m for m in ('src.config', 'src.gui', 'UnityPy', 'PIL', 'pystray') "
            "if m in sys.modules]; assert not bad, bad"
        )
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_exports_are_resolved_and_cached(self):
        import src

        self.assertEqual(
            set(src.__all__),
            {
                "__version__", "Config", "Dataminer", "DatamineCallbacks",
                "DataminePreview", "DatamineSummary", "DownloadMode", "HAS_UNITYPY",
                "RuntimeSettings", "ParserLabReport", "ParserLabStage",
                "format_parser_lab_summary", "run_parser_lab", "save_parser_lab_report",
            },
        )
        for name in src.__all__:
            self.assertIn(name, dir(src))
            value = getattr(src, name)
            self.assertIs(src.__dict__[name], value)


class CliArgumentTests(unittest.TestCase):
    def invoke(self, *args, encoding="utf-8"):
        env = dict(os.environ, PYTHONIOENCODING=encoding)
        return subprocess.run(
            [sys.executable, str(ROOT / "kyouka_asset_explorer.py"), *args],
            cwd=ROOT, env=env, capture_output=True, check=False,
        )

    def test_information_flags_and_cp932_output(self):
        for flag in ("--help", "--app-version"):
            with self.subTest(flag=flag):
                result = self.invoke(flag, encoding="cp932")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout.decode("utf-8"))

    def test_conflicting_and_abbreviated_options_are_usage_errors(self):
        for args in (
            ("--no-config", "--config", "unused.json"),
            ("--gui", "--no-config"),
            ("--app-vers",),
        ):
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
