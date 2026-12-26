"""Focused zero-network regression tests for --list-bundles --json, --manifest ... --json, and --bundle-list."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

import priconne_asset_extractor
from src import __version__
from src.bundle_content_index import (
    BundleContentIndex,
    BundleContentProfile,
    BundleContentSummary,
)
from src.cli import main as cli_main
from src.cli_json_reports import (
    LIST_BUNDLES_SCHEMA_VERSION,
    MAX_BUNDLE_LIST_BYTES,
    SYNC_BUNDLES_SCHEMA_VERSION,
    load_bundle_name_list,
    sanitize_cli_error_message,
)
from src.config import PricoHost, RuntimeSettings
from src.downloader import DownloadIntegrityError, RobustDownloader
from src.version_finder import _VersionResult

REPO_ROOT = Path(__file__).resolve().parent.parent

LIST_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "application_version",
        "command",
        "status",
        "truth_version",
        "manifest_filter",
        "manifests_matched",
        "complete",
        "count",
        "entries",
        "warnings",
        "error",
    }
)

SYNC_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "application_version",
        "command",
        "status",
        "truth_version",
        "manifest_filter",
        "manifests_matched",
        "output_dir",
        "effective_settings",
        "match_count",
        "complete",
        "summary",
        "results",
        "warnings",
        "error",
    }
)

SYNC_ITEM_REQUIRED_KEYS = frozenset(
    {
        "name",
        "raw_path",
        "manifest",
        "kind",
        "size_bytes",
        "content_md5",
        "bundle_path",
        "download_status",
        "integrity_checks",
        "conversion_status",
        "output_paths",
        "error",
    }
)

_JP_CHAR_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff\uff66-\uff9f]")


def _manifest_map_fetch(mapping: dict[str, str | Exception]):
    """Return a fake RobustDownloader.fetch_text matching manifest URL basenames."""

    def _fake_fetch(self_dl, url: str, **kwargs) -> str:
        key = url.rsplit("/", 1)[-1]
        if key not in mapping:
            resp = requests.Response()
            resp.status_code = 404
            raise requests.HTTPError(f"404 Not Found for url: {url}", response=resp)
        value = mapping[key]
        if isinstance(value, Exception):
            raise value
        return value

    return _fake_fetch


def _snapshot_tree(root: Path) -> set[str]:
    return {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
    }


class ListBundlesJsonTests(unittest.TestCase):
    def test_explicit_version_overrides_pin_preserves_literal_and_warns_duplicates(self) -> None:
        md5_a = "0123456789abcdef0123456789abcdef"
        pool_a = "deadbeefdeadbeefdeadbeefdeadbeef"
        pool_b = "cafebabecafebabecafebabecafebabe"
        manifests = {
            "manifest_assetmanifest": (
                "unit2_assetmanifest,aaaa1111aaaa1111aaaa1111aaaa1111,0,0,0\n"
                "storydata2_assetmanifest,bbbb2222bbbb2222bbbb2222bbbb2222,0,0,0\n"
            ),
            "unit2_assetmanifest": (
                f"a/unit_chara_name_1001.unity3d,{md5_a},{pool_a},0,18432\n"
                f"a/unit_chara_serif_108401png.unity3d,not_md5,{pool_b},0,16384\n"
                f"b/unit_chara_name_1001.unity3d,{md5_a},{pool_b},0,18432\n"
            ),
        }
        pinned_settings = RuntimeSettings(
            version=10060000,
            enable_convert=False,
            asset_content_profile=BundleContentProfile.STORY_ONLY.value,
            skip_unindexed_content_bundles=True,
        )
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=pinned_settings),
            patch(
                "src.config.RuntimeSettings.save",
                side_effect=AssertionError("RuntimeSettings.save() must never be called"),
            ),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(err_buf),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(
                [
                    "--list-bundles",
                    "--version",
                    "10071920",
                    "--manifest",
                    "^unit2_assetmanifest$",
                    "--bundle",
                    "^unit_chara_(?:name|serif)_",
                    "--json",
                ]
            )

        self.assertEqual(sys_exit.exception.code, 0)
        raw_out = out_buf.getvalue().strip()
        self.assertEqual(len(raw_out.splitlines()), 1)
        self.assertNotIn(pool_a, raw_out)
        self.assertNotIn(pool_b, raw_out)
        self.assertNotIn("https://", raw_out)
        payload = json.loads(raw_out)
        self.assertEqual(set(payload.keys()), LIST_REQUIRED_KEYS)
        self.assertEqual(payload["schema_version"], LIST_BUNDLES_SCHEMA_VERSION)
        self.assertEqual(payload["application_version"], __version__)
        self.assertEqual(payload["command"], "list_bundles")
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["truth_version"], "10071920")
        self.assertEqual(payload["manifests_matched"], ["unit2_assetmanifest"])
        self.assertTrue(payload["complete"])
        self.assertEqual(payload["count"], 3)
        self.assertEqual(payload["entries"][0]["name"], "unit_chara_name_1001.unity3d")
        self.assertEqual(payload["entries"][0]["content_md5"], md5_a)
        self.assertEqual(payload["entries"][0]["size_bytes"], 18432)
        self.assertEqual(payload["entries"][1]["name"], "unit_chara_serif_108401png.unity3d")
        self.assertEqual(payload["entries"][1]["raw_path"], "a/unit_chara_serif_108401png.unity3d")
        self.assertIsNone(payload["entries"][1]["content_md5"])
        self.assertTrue(any("Duplicate literal bundle name" in w for w in payload["warnings"]))
        self.assertIsNone(payload["error"])

    def test_story_lipsync_sound_movie_and_empty_match_vs_no_manifest(self) -> None:
        md5_s = "11112222333344445555666677778888"
        manifests = {
            "manifest_assetmanifest": (
                "storydata2_assetmanifest,aaaa,0,0,0\n"
                "lipsyncothers2_assetmanifest,bbbb,0,0,0\n"
            ),
            "storydata2_assetmanifest": (
                f"a/storydata_5012006.unity3d,{md5_s},pooltoken1111,0,4096\n"
            ),
            "lipsyncothers2_assetmanifest": (
                f"a/lipsyncothers_lipsync_love_1001.unity3d,{md5_s},pooltoken2222,0,2048\n"
            ),
            "soundmanifest": "v/vo_cmn_001.awb,0,poolsound3333,0,0\n",
            "movie2manifest": "m/story_001.usm,0,poolmovie4444,0,8192\n",
        }
        # Story + lipsync manifests
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(
                [
                    "--list-bundles",
                    "--version",
                    "10071920",
                    "--manifest",
                    "^(?:storydata2|lipsyncothers2)_assetmanifest$",
                    "--json",
                ]
            )
        self.assertEqual(sys_exit.exception.code, 0)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["count"], 2)
        self.assertEqual({e["manifest"] for e in payload["entries"]}, {"storydata2_assetmanifest", "lipsyncothers2_assetmanifest"})

        # Sound & movie with --file filter
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(
                [
                    "--list-bundles",
                    "--version",
                    "10071920",
                    "--manifest",
                    "^(?:soundmanifest|movie2manifest)$",
                    "--file",
                    "^(?:vo_cmn|story_)",
                    "--json",
                ]
            )
        self.assertEqual(sys_exit.exception.code, 0)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["count"], 2)
        kinds = {e["kind"]: e for e in payload["entries"]}
        self.assertIsNone(kinds["sound"]["size_bytes"])
        self.assertIsNone(kinds["sound"]["content_md5"])
        self.assertEqual(kinds["movie"]["size_bytes"], 8192)

        # Valid empty filter match -> ok, complete=True, exit 0
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(
                [
                    "--list-bundles",
                    "--version",
                    "10071920",
                    "--manifest",
                    "^storydata2_assetmanifest$",
                    "--bundle",
                    "^does_not_exist$",
                    "--json",
                ]
            )
        self.assertEqual(sys_exit.exception.code, 0)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["complete"])
        self.assertEqual(payload["count"], 0)

        # Missing manifest -> no_manifest, complete=False, exit 1
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(
                [
                    "--list-bundles",
                    "--version",
                    "10071920",
                    "--manifest",
                    "^nonexistent_manifest$",
                    "--json",
                ]
            )
        self.assertEqual(sys_exit.exception.code, 1)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["status"], "no_manifest")
        self.assertFalse(payload["complete"])
        self.assertEqual(payload["error"]["stage"], "manifest")

    def test_partial_parse_transport_http404_and_cancel_semantics(self) -> None:
        md5_a = "0123456789abcdef0123456789abcdef"
        manifests_partial = {
            "manifest_assetmanifest": "unit2_assetmanifest,aaaa,0,0,0\n",
            "unit2_assetmanifest": (
                f"a/unit_chara_name_1001.unity3d,{md5_a},pool1,0,1024\n"
                "corrupted_row_too_few_cols\n"
            ),
        }
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests_partial)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(["--list-bundles", "--version", "10071920", "--manifest", "^unit2_assetmanifest$", "--json"])
        self.assertEqual(sys_exit.exception.code, 1)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["status"], "partial")
        self.assertFalse(payload["complete"])
        self.assertEqual(payload["count"], 1)
        self.assertTrue(payload["warnings"])

        # Transport error -> retryable=True
        manifests_timeout = {
            "manifest_assetmanifest": requests.Timeout("timed out at https://cdn.example.invalid/secret?sig=abc"),
        }
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests_timeout)),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(["--list-bundles", "--version", "10071920", "--manifest", "^unit2_assetmanifest$", "--json"])
        self.assertEqual(sys_exit.exception.code, 1)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload["error"]["cause_code"], "transport_error")
        self.assertIs(payload["error"]["retryable"], True)
        self.assertNotIn("https://", payload["error"]["message"])
        self.assertNotIn("sig=abc", payload["error"]["message"])

        # HTTP 404 -> bad_request, retryable=False
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch({})),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(["--list-bundles", "--version", "99999999", "--manifest", "^unit2_assetmanifest$", "--json"])
        self.assertEqual(sys_exit.exception.code, 1)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["error"]["cause_code"], "bad_request")
        self.assertIs(payload["error"]["retryable"], False)

        # KeyboardInterrupt -> cancelled, exit 130
        out_buf = io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings()),
            patch.object(RobustDownloader, "fetch_text", side_effect=KeyboardInterrupt()),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as sys_exit,
        ):
            cli_main(["--list-bundles", "--version", "10071920", "--manifest", "^unit2_assetmanifest$", "--json"])
        self.assertEqual(sys_exit.exception.code, 130)
        payload = json.loads(out_buf.getvalue())
        self.assertEqual(payload["status"], "cancelled")
        self.assertFalse(payload["complete"])

    def test_strict_zero_disk_writes_including_live_probe_with_legacy_cwd_versions_json(self) -> None:
        md5_a = "0123456789abcdef0123456789abcdef"
        manifests = {
            "manifest_assetmanifest": "storydata2_assetmanifest,aaaa,0,0,0\n",
            "storydata2_assetmanifest": f"a/storydata_5012006.unity3d,{md5_a},pool1,0,4096\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_root = root / "app"
            cwd_dir = root / "cwd"
            out_dir = root / "out"
            app_root.mkdir()
            cwd_dir.mkdir()
            legacy_versions = cwd_dir / "versions.json"
            legacy_versions.write_text(
                json.dumps({PricoHost.JP.value: 10071900}),
                encoding="utf-8",
            )
            before_files = _snapshot_tree(root)
            before_bytes = legacy_versions.read_bytes()

            prev_cwd = Path.cwd()
            try:
                os.chdir(cwd_dir)
                settings = RuntimeSettings(output_dir=str(out_dir))
                fake_ver = _VersionResult(PricoHost.JP, 1, 10071920, "endpoint")
                with (
                    patch("src.config.APP_ROOT", app_root),
                    patch("src.cli.RuntimeSettings.load", return_value=settings),
                    patch("src.version_finder._discover_version", return_value=fake_ver),
                    patch(
                        "src.version_finder._publish_version",
                        side_effect=AssertionError("_publish_version must not be called in read-only mode"),
                    ),
                    patch.object(RobustDownloader, "fetch_text", new=_manifest_map_fetch(manifests)),
                    contextlib.redirect_stdout(io.StringIO()) as out_buf,
                    contextlib.redirect_stderr(io.StringIO()),
                    self.assertRaises(SystemExit) as sys_exit,
                ):
                    cli_main(["--list-bundles", "--manifest", "^storydata2_assetmanifest$", "--json"])
            finally:
                os.chdir(prev_cwd)

            self.assertEqual(sys_exit.exception.code, 0)
            payload = json.loads(out_buf.getvalue())
            self.assertEqual(payload["truth_version"], "10071920")
            self.assertEqual(payload["count"], 1)
            self.assertEqual(_snapshot_tree(root), before_files)
            self.assertEqual(legacy_versions.read_bytes(), before_bytes)
            self.assertFalse(out_dir.exists())
            self.assertFalse((app_root / "versions.json").exists())


class SyncBundlesJsonTests(unittest.TestCase):
    def _seed_manifests(self, out_dir: Path, version: int, files: dict[str, str]) -> None:
        m_dir = out_dir / "manifests" / str(version)
        m_dir.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (m_dir / name).write_text(content, encoding="utf-8")

    def test_quria_texture_sync_written_reused_skipped_existing_and_skip_any(self) -> None:
        raw_bytes = b"fake-unity-bundle-bytes"
        raw_md5 = hashlib.md5(raw_bytes).hexdigest()
        pool_tok = "feedfacefeedfacefeedfacefeedface"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "jp_textures"
            self._seed_manifests(
                out_dir,
                10071920,
                {
                    "manifest_assetmanifest": "unit2_assetmanifest,aaaa,0,0,0\n",
                    "unit2_assetmanifest": (
                        f"a/unit_chara_name_1001.unity3d,{raw_md5},{pool_tok},0,{len(raw_bytes)}\n"
                    ),
                },
            )
            png_target = out_dir / "a" / "unit" / "name" / "chara_name_1001.png"

            def _fake_download(self_dl, url, dest, **kwargs):
                dest = Path(dest)
                if dest.parent.name == "10071920":
                    return "skipped"
                if self_dl.should_skip(
                    dest,
                    expected_size=kwargs.get("expected_size", 0),
                    mode=kwargs.get("mode"),
                    expected_md5=kwargs.get("expected_md5", ""),
                ):
                    return "skipped"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw_bytes)
                return "downloaded"

            def _fake_extract_matching(self_bundle, *args, **kwargs):
                from src.cli_json_reports import (
                    record_existing_output,
                    record_written_output,
                )

                if png_target.exists():
                    record_existing_output(png_target)
                    return 0, 1, []
                png_target.parent.mkdir(parents=True, exist_ok=True)
                png_target.write_bytes(b"PNGDATA")
                record_written_output(png_target)
                return 1, 0, []

            base_settings = RuntimeSettings(
                output_dir=str(out_dir),
                convert_images=True,
                image_format=".png",
                flatten_extracted_output=False,
                prefix_extracted_filenames=False,
            )

            # Run 1: fresh download + written PNG (with --content-profile all to keep mock unit-level)
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=base_settings),
                patch(
                    "src.config.RuntimeSettings.save",
                    side_effect=AssertionError("RuntimeSettings.save() must never be called"),
                ),
                patch.object(RobustDownloader, "download", new=_fake_download),
                patch("src.asset_bundle.AssetBundle.extract_matching", new=_fake_extract_matching),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(err_buf),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--bundle",
                        r"^unit_chara_name_1001\.unity3d$",
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip",
                        "--convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 0)
            raw_out = out_buf.getvalue().strip()
            self.assertEqual(len(raw_out.splitlines()), 1)
            payload = json.loads(raw_out)
            self.assertEqual(set(payload.keys()), SYNC_REQUIRED_KEYS)
            self.assertEqual(payload["schema_version"], SYNC_BUNDLES_SCHEMA_VERSION)
            self.assertEqual(payload["status"], "ok")
            self.assertTrue(payload["complete"])
            self.assertEqual(payload["effective_settings"]["enable_convert"], True)
            self.assertEqual(payload["effective_settings"]["convert_images"], True)
            self.assertEqual(payload["effective_settings"]["delete_raw_after_convert"], False)
            self.assertEqual(payload["summary"]["downloaded"], 1)
            self.assertEqual(payload["summary"]["converted"], 1)
            item = payload["results"][0]
            self.assertEqual(set(item.keys()), SYNC_ITEM_REQUIRED_KEYS)
            self.assertEqual(item["download_status"], "downloaded")
            self.assertEqual(item["integrity_checks"], {"size_checked": True, "md5_checked": True, "passed": True})
            self.assertEqual(item["conversion_status"], "written")
            self.assertEqual(item["bundle_path"], "a/unit/assetbundle/unit_chara_name_1001.unity3d")
            self.assertEqual(item["output_paths"], ["a/unit/name/chara_name_1001.png"])
            self.assertEqual(item["size_bytes"], len(raw_bytes))
            self.assertEqual(item["content_md5"], raw_md5)

            # Run 2: DownloadMode.SKIP reuses verified cache + skipped_existing PNG path
            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=base_settings),
                patch.object(RobustDownloader, "download", new=_fake_download),
                patch("src.asset_bundle.AssetBundle.extract_matching", new=_fake_extract_matching),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--bundle",
                        r"^unit_chara_name_1001\.unity3d$",
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip",
                        "--convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 0)
            payload2 = json.loads(out_buf.getvalue())
            self.assertEqual(payload2["summary"]["reused"], 1)
            item2 = payload2["results"][0]
            self.assertEqual(item2["download_status"], "reused_cache")
            self.assertEqual(item2["integrity_checks"], {"size_checked": True, "md5_checked": True, "passed": True})
            self.assertEqual(item2["conversion_status"], "skipped_existing")
            self.assertEqual(item2["output_paths"], ["a/unit/name/chara_name_1001.png"])

            # Run 3: DownloadMode.SKIP_ANY reports skipped + null integrity checks
            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=base_settings),
                patch.object(RobustDownloader, "download", new=_fake_download),
                patch("src.asset_bundle.AssetBundle.extract_matching", new=_fake_extract_matching),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--bundle",
                        r"^unit_chara_name_1001\.unity3d$",
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip_any",
                        "--convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 0)
            payload3 = json.loads(out_buf.getvalue())
            self.assertEqual(payload3["summary"]["skipped"], 1)
            item3 = payload3["results"][0]
            self.assertEqual(item3["download_status"], "skipped")
            self.assertEqual(item3["integrity_checks"], {"size_checked": False, "md5_checked": False, "passed": None})

    def test_misora_story_and_lipsync_no_convert_json_and_bundle_list(self) -> None:
        story_bytes = b"raw-story-bundle-5012006"
        lipsync_bytes = b"raw-lipsync-bundle-1001"
        story_md5 = hashlib.md5(story_bytes).hexdigest()
        lipsync_md5 = hashlib.md5(lipsync_bytes).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "cdn_root"
            self._seed_manifests(
                out_dir,
                10071920,
                {
                    "manifest_assetmanifest": (
                        "storydata2_assetmanifest,aaaa,0,0,0\n"
                        "lipsyncothers2_assetmanifest,bbbb,0,0,0\n"
                    ),
                    "storydata2_assetmanifest": (
                        f"a/storydata_5012006.unity3d,{story_md5},poolstory1,0,{len(story_bytes)}\n"
                        f"a/storydata_50120060.unity3d,{story_md5},poolstory2,0,{len(story_bytes)}\n"
                    ),
                    "lipsyncothers2_assetmanifest": (
                        f"a/lipsyncothers_lipsync_love_1001.unity3d,{lipsync_md5},poollip1,0,{len(lipsync_bytes)}\n"
                    ),
                },
            )
            bundle_list = root / "targets.txt"
            bundle_list.write_text(
                "\nstorydata_5012006.unity3d\nlipsyncothers_lipsync_love_1001.unity3d\n",
                encoding="utf-8",
            )

            def _fake_download(self_dl, url, dest, **kwargs):
                dest = Path(dest)
                if dest.parent.name == "10071920":
                    return "skipped"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(story_bytes if "storydata_" in dest.name else lipsync_bytes)
                return "downloaded"

            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(out_dir))),
                patch.object(RobustDownloader, "download", new=_fake_download),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^(?:storydata2|lipsyncothers2)_assetmanifest$",
                        "--bundle-list",
                        str(bundle_list),
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip",
                        "--no-convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )

            self.assertEqual(sys_exit.exception.code, 0)
            payload = json.loads(out_buf.getvalue())
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["truth_version"], "10071920")
            self.assertEqual(payload["match_count"], 2)
            self.assertFalse(payload["effective_settings"]["enable_convert"])
            self.assertFalse(payload["effective_settings"]["convert_images"])
            self.assertFalse(payload["effective_settings"]["delete_raw_after_convert"])
            by_name = {item["name"]: item for item in payload["results"]}
            self.assertNotIn("storydata_50120060.unity3d", by_name)
            story_item = by_name["storydata_5012006.unity3d"]
            self.assertEqual(story_item["bundle_path"], "a/storydata/assetbundle/storydata_5012006.unity3d")
            self.assertEqual(story_item["conversion_status"], "disabled")
            self.assertEqual(story_item["output_paths"], [])
            self.assertEqual(story_item["size_bytes"], len(story_bytes))
            self.assertEqual(story_item["content_md5"], story_md5)
            self.assertEqual(story_item["integrity_checks"], {"size_checked": True, "md5_checked": True, "passed": True})
            lip_item = by_name["lipsyncothers_lipsync_love_1001.unity3d"]
            self.assertEqual(
                lip_item["bundle_path"],
                "a/lipsyncothers/assetbundle/lipsyncothers_lipsync_love_1001.unity3d",
            )
            self.assertEqual(lip_item["conversion_status"], "disabled")

    def test_policy_skipped_no_matching_images_and_failure_statuses(self) -> None:
        raw_bytes = b"bundle-bytes"
        raw_md5 = hashlib.md5(raw_bytes).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            self._seed_manifests(
                out_dir,
                10071920,
                {
                    "manifest_assetmanifest": "unit2_assetmanifest,aaaa,0,0,0\n",
                    "unit2_assetmanifest": (
                        f"a/unit_cached_skip.unity3d,{raw_md5},poolskip1,0,{len(raw_bytes)}\n"
                        f"a/unit_no_img.unity3d,{raw_md5},poolnoimg,0,{len(raw_bytes)}\n"
                    ),
                },
            )
            # Pre-index unit_cached_skip.unity3d as having 0 images so preview_targets filters it
            idx = BundleContentIndex(out_dir / ".kyouka_bundle_index.json")
            idx.store(
                "poolskip1",
                len(raw_bytes),
                "a/unit_cached_skip.unity3d",
                "unit_cached_skip.unity3d",
                BundleContentSummary(text_assets=1, image_assets=0, scan_status="complete"),
                manifest_content_md5=raw_md5,
            )

            def _fake_download(self_dl, url, dest, **kwargs):
                dest = Path(dest)
                if dest.parent.name == "10071920":
                    return "skipped"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw_bytes)
                return "downloaded"

            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(out_dir), convert_images=True, convert_text=False, convert_storydata=False)),
                patch.object(RobustDownloader, "download", new=_fake_download),
                patch("src.asset_bundle.AssetBundle.extract_matching", return_value=(0, 1, [])),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--bundle",
                        "^unit_no_img\\.unity3d$",
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip",
                        "--convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 0)
            payload = json.loads(out_buf.getvalue())
            self.assertEqual(payload["results"][0]["conversion_status"], "no_matching_images")
            self.assertEqual(payload["results"][0]["output_paths"], [])

            # Cached policy skip with --content-profile images (bundle filtered out in preview_targets!)
            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(out_dir))),
                patch("src.dataminer.HAS_UNITYPY", True),
                patch.object(RobustDownloader, "download", new=_fake_download),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--bundle",
                        "^unit_cached_skip\\.unity3d$",
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip",
                        "--convert",
                        "--content-profile",
                        "images",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 0)
            payload_skip = json.loads(out_buf.getvalue())
            self.assertEqual(payload_skip["status"], "ok")
            self.assertEqual(payload_skip["match_count"], 1)
            self.assertEqual(payload_skip["results"][0]["conversion_status"], "skipped_by_policy")
            self.assertIsNone(payload_skip["results"][0]["bundle_path"])

    def test_integrity_error_partial_batch_manifest_error_and_redaction(self) -> None:
        raw_bytes = b"good-bundle-data"
        raw_md5 = hashlib.md5(raw_bytes).hexdigest()
        secret_pool = "abcdef1234567890abcdef1234567890"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            self._seed_manifests(
                out_dir,
                10071920,
                {
                    "manifest_assetmanifest": "unit2_assetmanifest,aaaa,0,0,0\n",
                    "unit2_assetmanifest": (
                        f"a/unit_good.unity3d,{raw_md5},poolgood1111,0,{len(raw_bytes)}\n"
                        f"a/unit_bad.unity3d,{raw_md5},{secret_pool},0,{len(raw_bytes)}\n"
                    ),
                },
            )

            def _mixed_download(self_dl, url, dest, **kwargs):
                dest = Path(dest)
                if dest.parent.name == "10071920":
                    return "skipped"
                if "unit_bad" in dest.name:
                    raise DownloadIntegrityError(
                        f"Content MD5 mismatch at https://cdn.example.invalid/dl/pool/AssetBundles/ab/{secret_pool}"
                    )
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw_bytes)
                return "downloaded"

            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(out_dir))),
                patch.object(RobustDownloader, "download", new=_mixed_download),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--output",
                        str(out_dir),
                        "--mode",
                        "skip",
                        "--no-convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 1)
            raw_out = out_buf.getvalue()
            self.assertNotIn("https://", raw_out)
            self.assertNotIn(secret_pool, raw_out)
            payload = json.loads(raw_out)
            self.assertEqual(payload["status"], "partial")
            self.assertEqual(payload["summary"]["downloaded"], 1)
            self.assertEqual(payload["summary"]["failed_downloads"], 1)
            bad = {r["name"]: r for r in payload["results"]}["unit_bad.unity3d"]
            self.assertEqual(bad["download_status"], "failed")
            self.assertIsNone(bad["bundle_path"])
            self.assertEqual(bad["conversion_status"], "not_run")
            self.assertEqual(bad["integrity_checks"], {"size_checked": True, "md5_checked": True, "passed": False})
            self.assertEqual(bad["error"]["stage"], "integrity")
            self.assertEqual(bad["error"]["cause_code"], "integrity_mismatch")
            self.assertIs(bad["error"]["retryable"], False)

        # Manifest fetch failure inside preview_targets -> status=error, complete=False, exit 1
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out_err"
            self._seed_manifests(
                out_dir,
                10071920,
                {"manifest_assetmanifest": "unit2_assetmanifest,aaaa,0,0,0\n"},
            )

            def _fail_submanifest(self_dl, url, dest, **kwargs):
                if Path(dest).name == "manifest_assetmanifest":
                    return "skipped"
                raise requests.ConnectionError("connection reset by peer")

            out_buf = io.StringIO()
            with (
                patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(out_dir))),
                patch.object(RobustDownloader, "download", new=_fail_submanifest),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as sys_exit,
            ):
                cli_main(
                    [
                        "--version",
                        "10071920",
                        "--manifest",
                        "^unit2_assetmanifest$",
                        "--output",
                        str(out_dir),
                        "--no-convert",
                        "--content-profile",
                        "all",
                        "--json",
                    ]
                )
            self.assertEqual(sys_exit.exception.code, 1)
            payload = json.loads(out_buf.getvalue())
            self.assertEqual(payload["status"], "error")
            self.assertFalse(payload["complete"])
            self.assertEqual(payload["error"]["stage"], "manifest")
            self.assertEqual(payload["error"]["cause_code"], "transport_error")


class CliValidationIsolationAndEntrypointTests(unittest.TestCase):
    def test_argparse_validation_matrix_exits_2(self) -> None:
        invalid_cases = (
            ["--json"],
            ["--list-bundles"],
            ["--list-bundles", "--manifest", "unit", "--output", "."],
            ["--list-bundles", "--manifest", "unit", "--mode", "skip"],
            ["--list-bundles", "--manifest", "unit", "--convert"],
            ["--list-bundles", "--manifest", "unit", "--no-convert"],
            ["--list-bundles", "--manifest", "unit", "--content-profile", "images"],
            ["--list-bundles", "--manifest", "unit", "--gui"],
            ["--list-bundles", "--manifest", "unit", "--cli"],
            ["--list-bundles", "--update-master-db", "--manifest", "unit"],
            ["--manifest", "unit", "--convert", "--no-convert"],
            ["--manifest", "unit", "--version", "0"],
            ["--manifest", "unit", "--version", "-5"],
            ["--manifest", "unit", "--content-profile", "images_only"],
            ["--bundle-list", "names.txt"],
            ["--manifest", "unit", "--bundle-list", "names.txt", "--bundle", "foo"],
            ["--manifest", "unit", "--bundle-list", "names.txt", "--literal"],
            ["--manifest", "unit", "--json", "--gui"],
            ["--manifest", "unit", "--json", "--cli"],
        )
        for argv in invalid_cases:
            with self.subTest(argv=argv):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as sys_exit:
                    cli_main(argv)
                self.assertEqual(sys_exit.exception.code, 2)

    def test_bundle_list_validation_and_sanitizer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                load_bundle_name_list(root / "missing.txt")
            empty = root / "empty.txt"
            empty.write_text("   \n\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_bundle_name_list(empty)
            huge = root / "huge.txt"
            huge.write_bytes(b"a\n" * ((MAX_BUNDLE_LIST_BYTES // 2) + 10))
            with self.assertRaises(ValueError):
                load_bundle_name_list(huge)

        cleaned = sanitize_cli_error_message(
            "Error at https://cdn.example.invalid/dl/pool/AssetBundles/ab/deadbeef00112233?token=xyz",
            redact_tokens=("deadbeef00112233",),
        )
        self.assertNotIn("https://", cleaned)
        self.assertNotIn("deadbeef00112233", cleaned)
        self.assertNotIn("token=xyz", cleaned)

    def test_missing_requests_entrypoint_json_fallbacks(self) -> None:
        cases = (
            (["--list-bundles", "--manifest", "^unit2_assetmanifest$", "--version", "10071920", "--json"], "list_bundles", LIST_REQUIRED_KEYS),
            (["--manifest=^storydata2_assetmanifest$", "--no-convert", "--json"], "sync_bundles", SYNC_REQUIRED_KEYS),
        )
        for argv, expected_cmd, expected_keys in cases:
            with self.subTest(argv=argv):
                out_buf = io.StringIO()
                err_buf = io.StringIO()
                with (
                    patch("importlib.util.find_spec", return_value=None),
                    contextlib.redirect_stdout(out_buf),
                    contextlib.redirect_stderr(err_buf),
                    self.assertRaises(SystemExit) as sys_exit,
                ):
                    priconne_asset_extractor._ensure_requests(argv)
                self.assertEqual(sys_exit.exception.code, 1)
                self.assertEqual(err_buf.getvalue(), "")
                payload = json.loads(out_buf.getvalue())
                self.assertEqual(set(payload.keys()), expected_keys)
                self.assertEqual(payload["command"], expected_cmd)
                self.assertEqual(payload["status"], "error")
                self.assertFalse(payload["complete"])
                self.assertEqual(payload["error"]["cause_code"], "bad_request")

    def test_subprocess_import_isolation_for_list_bundles_and_no_convert_sync(self) -> None:
        snippet = """
import hashlib, json, sys, tempfile
from pathlib import Path
from unittest.mock import patch
from src.cli import main
from src.config import RuntimeSettings
from src.downloader import RobustDownloader

raw = b"story-payload"
md5 = hashlib.md5(raw).hexdigest()
manifests = {
    "manifest_assetmanifest": "storydata2_assetmanifest,aaaa,0,0,0\\n",
    "storydata2_assetmanifest": f"a/storydata_5012006.unity3d,{md5},pool1,0,{len(raw)}\\n",
}

def fake_fetch(self_dl, url, **kwargs):
    return manifests[url.rsplit("/", 1)[-1]]

def fake_download(self_dl, url, dest, **kwargs):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.name in manifests:
        dest.write_text(manifests[dest.name], encoding="utf-8")
    else:
        dest.write_bytes(raw)
    return "downloaded"

with tempfile.TemporaryDirectory() as tmp:
    out_dir = Path(tmp) / "out"
    with patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(out_dir))):
        with patch.object(RobustDownloader, "fetch_text", new=fake_fetch):
            try:
                main(["--list-bundles", "--version", "10071920", "--manifest", "^storydata2_assetmanifest$", "--json"])
            except SystemExit as exc:
                assert exc.code == 0, exc.code
        with patch.object(RobustDownloader, "download", new=fake_download):
            try:
                main(["--version", "10071920", "--manifest", "^storydata2_assetmanifest$", "--output", str(out_dir), "--mode", "skip", "--no-convert", "--content-profile", "all", "--json"])
            except SystemExit as exc:
                assert exc.code == 0, exc.code

forbidden = ("tkinter", "src.gui", "UnityPy", "PIL", "pystray")
loaded = [name for name in forbidden if name in sys.modules]
if loaded:
    print(f"FORBIDDEN_IMPORTED={loaded}", file=sys.stderr)
    sys.exit(99)
"""
        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Subprocess failed (rc={proc.returncode}): stderr={proc.stderr!r}, stdout={proc.stdout!r}",
        )
        lines = [line for line in proc.stdout.strip().splitlines() if line.strip()]
        self.assertEqual(len(lines), 2)
        list_payload = json.loads(lines[0])
        sync_payload = json.loads(lines[1])
        self.assertEqual(list_payload["command"], "list_bundles")
        self.assertEqual(sync_payload["command"], "sync_bundles")
        self.assertEqual(sync_payload["results"][0]["conversion_status"], "disabled")

    def test_zero_raw_japanese_characters_in_touched_files(self) -> None:
        targets = (
            REPO_ROOT / "src" / "cli_json_reports.py",
            REPO_ROOT / "src" / "cli.py",
            REPO_ROOT / "src" / "dataminer.py",
            REPO_ROOT / "src" / "dataminer_workers.py",
            REPO_ROOT / "src" / "downloader.py",
            REPO_ROOT / "src" / "version_finder.py",
            REPO_ROOT / "src" / "config.py",
            REPO_ROOT / "src" / "manifests" / "abstract_manifest.py",
            REPO_ROOT / "src" / "manifests" / "asset_manifest.py",
            REPO_ROOT / "src" / "manifests" / "manifest.py",
            REPO_ROOT / "src" / "manifests" / "sound_manifest.py",
            REPO_ROOT / "src" / "manifests" / "movie_manifest.py",
            REPO_ROOT / "src" / "files" / "bundle_file.py",
            REPO_ROOT / "src" / "files" / "sound_file.py",
            REPO_ROOT / "src" / "files" / "movie_file.py",
            REPO_ROOT / "src" / "monobehaviour_extractors.py",
            REPO_ROOT / "priconne_asset_extractor.py",
            REPO_ROOT / "tests" / "test_cli_bundle_json.py",
        )
        for path in targets:
            with self.subTest(path=path.name):
                content = path.read_text(encoding="utf-8")
                match = _JP_CHAR_RE.search(content)
                self.assertIsNone(
                    match,
                    f"Unexpected raw Japanese character in {path.name}: {match.group(0) if match else ''!r}",
                )


if __name__ == "__main__":
    unittest.main()
