"""Headless CLI contracts for atlas operations."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import priconne_asset_extractor
from src.cli import main as cli_main


class AtlasCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.meta = self.root / "atlas.atlas.json"
        self.page = self.root / "atlas.png"
        Image.new("RGBA", (4, 4), (1, 2, 3, 255)).save(self.page)
        self.meta.write_text(json.dumps({"schema_version": 1, "source_type": "NGUI.UIAtlas",
            "coordinate_origin": "top_left_pixels", "sprite_count": 1, "texture_width": 4,
            "texture_height": 4, "sprites": [{"name": "one", "x": 0, "y": 0,
            "width": 2, "height": 2}]}), encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _invoke(self, args, entry=cli_main):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                entry(args)
            except SystemExit as exc:
                code = exc.code
            else:
                code = 0
        return code, out.getvalue(), err.getvalue()

    def test_direct_and_legacy_launcher_json_slice(self) -> None:
        output = self.root / "sliced"
        args = ["--atlas-slice", str(self.meta), "--output", str(output), "--json"]
        code, stdout, _ = self._invoke(args)
        self.assertEqual(code, 0)
        payload = json.loads(stdout)
        self.assertEqual(payload["operation"], "slice")
        self.assertEqual(payload["counts"]["sliced"], 1)
        self.assertEqual(stdout.count("\n"), 1)

    def test_equals_syntax_and_launcher_dispatch(self) -> None:
        output = self.root / "sliced-equals"
        args = [f"--atlas-slice={self.meta}", f"--output={output}", "--json"]
        with patch.object(priconne_asset_extractor, "_ensure_requests"):
            code, stdout, _ = self._invoke(args, priconne_asset_extractor.main)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["outcome"], "ok")

    def test_compare_and_rebuild_json(self) -> None:
        folder = self.root / "sprites"
        folder.mkdir()
        Image.new("RGBA", (2, 2), (1, 2, 3, 255)).save(folder / "one.png")
        code, stdout, _ = self._invoke(["--atlas-compare", str(self.meta), "--atlas-target", str(folder), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["counts"]["unchanged"], 1)
        output = self.root / "rebuilt"
        code, stdout, _ = self._invoke(["--atlas-rebuild", str(self.meta), "--atlas-sprites", str(folder),
                                        "--output", str(output), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["counts"]["supplied_unchanged"], 1)

    def test_error_exit_and_invalid_flag_matrix(self) -> None:
        code, stdout, _ = self._invoke(["--atlas-slice", str(self.root / "missing.json"),
                                        "--output", str(self.root / "out"), "--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout)["counts"], {})
        invalid = [
            ["--atlas-slice", str(self.meta)],
            ["--atlas-slice", str(self.meta), "--output", "x", "--atlas-target", "y"],
            ["--atlas-slice", str(self.meta), "--output", "x", "--output", "y"],
            ["--atlas-compare", str(self.meta), "--atlas-target", "x", "--atlas-target-page", "p", "--atlas-target", "q"],
            ["--atlas-rebuild", str(self.meta), "--atlas-sprites", "s", "--output", "o", "--restore-canvas"],
        ]
        for args in invalid:
            with self.subTest(args=args):
                code, _, err = self._invoke(args)
                self.assertEqual(code, 2)
                self.assertTrue(err)

    def test_missing_requests_json_path_is_atlas_error_payload(self) -> None:
        output = io.StringIO()
        args = ["--atlas-slice", str(self.meta), "--output", str(self.root / "out"), "--json"]
        with (
            patch("priconne_asset_extractor.importlib.util.find_spec", return_value=None),
            contextlib.redirect_stdout(output),
            self.assertRaises(SystemExit) as raised,
        ):
            priconne_asset_extractor._ensure_requests(args)
        self.assertEqual(raised.exception.code, 1)
        payload = json.loads(output.getvalue())
        self.assertEqual((payload["operation"], payload["outcome"]), ("slice", "error"))
        self.assertEqual(payload["counts"], {})


if __name__ == "__main__":
    unittest.main()
