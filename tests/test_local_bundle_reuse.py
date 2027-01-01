"""Verify local bundle reuse without contacting a CDN."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from src import local_bundle_reuse as reuse
from src.asset_bundle import AssetBundle
from src.cli import main as cli_main
from src.config import DownloadMode, RuntimeSettings
from src.dataminer import DatamineCallbacks, Dataminer
from src.downloader import RobustDownloader, TransferTelemetryMailbox
from src.raw_cleanup import RawCleanup

DATA = b"local bundle fixture"
SIZE = len(DATA)
MD5 = hashlib.md5(DATA, usedforsecurity=False).hexdigest()


class LocalBundleReuseTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.dest = self.root / "out" / "storydata_raw.unity3d"
        self.dest.parent.mkdir()
        self.index = reuse.LocalBundleReuseIndex(self.root)

    def put(self, path, data=DATA):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def attempt(self, *, size=SIZE, md5=MD5):
        return self.index.try_reuse_into(self.dest, expected_size=size, expected_md5=md5)

    def test_sibling_fast_path_and_lazy_fallback_make_independent_copies(self):
        sibling = self.put(self.dest.with_name("raw.unity3d"))
        fallback = self.put(self.root / "archive" / "other.unity3d")
        with patch.object(reuse, "walk_bundles", wraps=reuse.walk_bundles) as walk:
            self.assertEqual(self.attempt().source_path, sibling)
            walk.assert_not_called()
            self.assertFalse(sibling.samefile(self.dest))
            self.dest.unlink()
            sibling.unlink()
            self.assertEqual(self.attempt().source_path, fallback)
            walk.assert_called_once()
            for path in (fallback, self.dest):
                self.assertEqual(path.stat().st_nlink, 1)
                self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), hashlib.sha256(DATA).digest())

    def test_strict_size_digest_and_nonbundle_exclusion(self):
        sibling = self.put(self.dest.with_name("raw.unity3d"), b"x" * len(DATA))
        self.put(self.root / "master.cdb")
        self.put(self.root / "master.sig")
        with patch.object(reuse, "walk_bundles", wraps=reuse.walk_bundles) as walk:
            self.assertIsNone(self.attempt(md5=""))
            self.assertIsNone(self.attempt(size=0))
            self.assertIsNone(self.attempt(size=-1))
            walk.assert_not_called()
        self.assertIsNone(self.attempt())
        sibling.write_bytes(DATA)
        self.assertIsNone(self.attempt(size=len(DATA) + 1))
        self.assertFalse(self.dest.exists())

    def test_symlink_candidates_are_excluded(self):
        source = self.put(self.root / "master.cdb")
        try:
            self.dest.with_name("raw.unity3d").symlink_to(source)
        except OSError as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")
        self.assertIsNone(self.attempt())
        self.assertFalse(self.dest.exists())

    def test_publication_respects_concurrent_destination(self):
        sibling = self.put(self.dest.with_name("raw.unity3d"))
        for other in (DATA, b"x" * len(DATA)):
            with self.subTest(verified=other == DATA):
                def race(_temp, dest, data=other):
                    dest.write_bytes(data)
                    raise FileExistsError(dest)

                with patch.object(reuse, "rename_no_clobber", side_effect=race):
                    if other == DATA:
                        self.assertEqual(self.attempt().source_path, sibling)
                    else:
                        with self.assertRaisesRegex(OSError, "Concurrent destination"):
                            self.attempt()
                self.assertEqual(self.dest.read_bytes(), other)
                self.dest.unlink()
        self.assertEqual(list(self.dest.parent.iterdir()), [sibling])

    def test_changed_source_and_copy_cancellation_clean_staging(self):
        source = self.put(self.dest.with_name("raw.unity3d"))
        event = threading.Event()
        self.index = reuse.LocalBundleReuseIndex(self.root, cancel_event=event)
        stream = self.index._stream_md5

        def mutate(path, size, output=None):
            if output is not None:
                path.write_bytes(b"x" * size)
            return stream(path, size, output)

        def cancel(path, size, output=None):
            if output is not None:
                output.write(b"partial")
                event.set()
            return stream(path, size, output)

        with patch.object(self.index, "_stream_md5", side_effect=mutate):
            self.assertIsNone(self.attempt())
        self.assertEqual(list(self.dest.parent.iterdir()), [source])
        source.write_bytes(DATA)
        with (
            patch.object(self.index, "_stream_md5", side_effect=cancel),
            self.assertRaises(reuse.LocalReuseCancelled),
        ):
            self.attempt()
        self.assertEqual(list(self.dest.parent.iterdir()), [source])
        self.assertEqual(source.read_bytes(), DATA)

    def test_pipeline_skip_preserves_raw_and_other_modes_bypass(self):
        logs = []
        mailbox = TransferTelemetryMailbox()
        callbacks = DatamineCallbacks(on_log=lambda _level, message: logs.append(message),
                                     transfer_mailbox=mailbox)
        bundle = AssetBundle("a/storydata_raw.unity3d", "pool", len(DATA), base_dir=self.root,
                             content_md5=MD5)
        source = self.put(bundle.path.with_name("raw.unity3d"))
        for mode in (DownloadMode.SKIP, DownloadMode.REDOWNLOAD, DownloadMode.SKIP_ANY):
            with self.subTest(mode=mode):
                bundle.path.unlink(missing_ok=True)
                settings = RuntimeSettings(output_dir=str(self.root), download_mode=mode.value, enable_convert=True)
                miner = Dataminer(version=10071920, settings=settings)
                with (
                    patch("src.dataminer.LocalBundleReuseIndex", wraps=reuse.LocalBundleReuseIndex) as index,
                    patch.object(AssetBundle, "download", return_value="skipped") as download,
                    patch.object(RobustDownloader, "download", side_effect=AssertionError("unexpected HTTP")) as http,
                    patch("src.dataminer.RawCleanup", wraps=RawCleanup)
                    as cleanup,
                ):
                    summary = miner._run_pipeline(
                        bundles=[bundle], sounds=[], movies=[], file_filter="", literal=False,
                        settings=settings, workers=1, callbacks=callbacks, delete_raw_after_convert=True,
                    )
                http.assert_not_called()
                self.assertEqual((summary.skipped, summary.downloaded, mailbox.snapshot().active_http_count), (1, 0, 0))
                if mode == DownloadMode.SKIP:
                    index.assert_called_once()
                    download.assert_not_called()
                    cleanup.assert_called_once()
                    self.assertTrue(any("[REUSE]" in message for message in logs))
                    self.assertEqual(bundle.path.read_bytes(), DATA)
                else:
                    index.assert_not_called()
                    download.assert_called_once()
                    self.assertFalse(bundle.path.exists())
        self.assertEqual(source.read_bytes(), DATA)

    def test_manifest_json_reports_verified_reuse(self):
        manifests = self.root / "manifests" / "10071920"
        self.put(manifests / "manifest_assetmanifest", b"storydata2_assetmanifest,aaaa,0,0,0\n")
        self.put(manifests / "storydata2_assetmanifest",
                 f"a/storydata_raw.unity3d,{MD5},poolstory1,0,{len(DATA)}\n".encode())
        raw_dir = self.root / "a" / "storydata" / "assetbundle"
        source = self.put(raw_dir / "raw.unity3d")

        def no_bundle_download(_downloader, _url, dest, **_kwargs):
            if Path(dest).parent == manifests:
                return "skipped"
            self.fail(f"Unexpected bundle download for {dest}")

        out, err = io.StringIO(), io.StringIO()
        with (
            patch("src.cli.RuntimeSettings.load", return_value=RuntimeSettings(output_dir=str(self.root))),
            patch.object(RobustDownloader, "download", new=no_bundle_download),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as exc,
        ):
            cli_main(["--version", "10071920", "--manifest", "storydata2_assetmanifest", "--output",
                      str(self.root), "--mode", "skip", "--no-convert", "--json"])
        self.assertEqual(exc.exception.code, 0, err.getvalue())
        item, = json.loads(out.getvalue())["results"]
        self.assertEqual(item["download_status"], "reused_cache")
        self.assertEqual(item["integrity_checks"], {"size_checked": True, "md5_checked": True, "passed": True})
        self.assertEqual(source.read_bytes(), DATA)
        self.assertEqual((raw_dir / "storydata_raw.unity3d").read_bytes(), DATA)
