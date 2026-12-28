"""Offline bundle naming regressions with disposable local fixtures."""
from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import priconne_asset_extractor as launcher
from src import bundle_renamer as renamer
from src.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[1]
HEAVY_MODULES = {"tkinter", "src.gui", "UnityPy", "PIL", "pystray"}


class BundleRenamerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.journal = self.root / renamer.BUNDLE_RENAME_JOURNAL_FILENAME

    def put(self, name, data=b"bundle"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_auto_preview_and_forced_family_rejection(self):
        sources = {
            "a/storydata/1.unity3d": "a/storydata/storydata_1.unity3d",
            "a/lipsyncothers/love_1.unity3d": "a/lipsyncothers/lipsyncothers_lipsync_love_1.unity3d",
        }
        for source in sources:
            self.put(source)
        for name in ("a/storydata/master.cdb", "a/lipsyncothers/master.sig", "outside.unity3d"):
            self.put(name)
        before = sorted(self.root.rglob("*"))
        plan = renamer.plan_bundle_renames(self.root)
        self.assertEqual({item.source_rel: item.destination_rel for item in plan.items}, sources)
        self.assertEqual(sorted(self.root.rglob("*")), before)
        self.assertEqual(renamer.apply_bundle_renames(self.root, plan=plan).counts, {"renamed": 2})
        self.assertEqual(renamer.plan_bundle_renames(self.root).items[0].status, "already_canonical")
        for family, other in (("storydata", "lipsyncothers"), ("lipsyncothers", "storydata")):
            with self.subTest(family=family):
                rows = renamer.plan_bundle_renames(self.root, mode=family).items
                statuses = {Path(row.source_rel).name: row.status for row in rows}
                self.assertEqual(statuses["outside.unity3d"], "rename")
                self.assertEqual(next(status for name, status in statuses.items() if name.startswith(other)),
                                 "skipped_unsafe")

    def test_converging_and_casefolded_collisions(self):
        originals = (
            "love_1413.unity3d", "lipsync_love_1413.unity3d",
            "love_22.unity3d", "LIPSYNCOTHERS_LIPSYNC_LOVE_22.UNITY3D",
        )
        for name in originals:
            self.put(name)
        result = renamer.apply_bundle_renames(self.root, mode="lipsyncothers")
        self.assertEqual(result.counts, {"collision": 3, "already_canonical": 1})
        self.assertEqual({path.name for path in self.root.glob("*.unity3d")} |
                         {path.name for path in self.root.glob("*.UNITY3D")}, set(originals))
        self.assertFalse(self.journal.exists())

    def test_game_root_markers(self):
        for marker in ("UnityPlayer.dll", "GameAssembly.dll", "princessconnectredive_data", "priconner_data"):
            with self.subTest(marker=marker):
                directory = self.root / marker.split(".")[0]
                child = self.put(f"{directory.name}/assets/raw.unity3d")
                self.put(f"{directory.name}/{marker}")
                with self.assertRaises(ValueError):
                    renamer.plan_bundle_renames(child.parent, mode="storydata")
    def test_linked_paths_and_dangling_destination(self):
        raw = self.put("raw.unity3d")
        target = self.root / "storydata_raw.unity3d"
        try:
            target.symlink_to(self.root / "missing")
        except OSError as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")
        (self.root / "alias.unity3d").symlink_to(raw)
        alias_dir = self.root / "alias"
        alias_dir.symlink_to(raw.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            renamer.plan_bundle_renames(alias_dir, mode="storydata")
        rows = renamer.plan_bundle_renames(self.root, mode="storydata").items
        self.assertEqual([(row.source_rel, row.status) for row in rows], [("raw.unity3d", "collision")])

    @unittest.skipUnless(os.name == "nt", "Windows junctions")
    def test_junction_is_not_walked(self):
        real = self.put("target/raw.unity3d").parent
        alias = self.root / "junction"
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(real)],
                                capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        try:
            with self.assertRaises(ValueError):
                renamer.plan_bundle_renames(alias, mode="storydata")
            rows = renamer.plan_bundle_renames(self.root, mode="storydata").items
            self.assertEqual([row.source_rel for row in rows], ["target/raw.unity3d"])
        finally:
            alias.rmdir()

    def test_corrupt_journal_backup_batches_and_latest_revert(self):
        self.journal.write_bytes(b"{broken")
        first = self.put("a.unity3d")
        one = renamer.apply_bundle_renames(self.root, mode="storydata")
        second = self.put("b.unity3d", b"other")
        two = renamer.apply_bundle_renames(self.root, mode="storydata")
        doc = json.loads(self.journal.read_bytes())
        self.assertEqual([batch["batch_id"] for batch in doc["batches"]], [one.batch_id, two.batch_id])
        self.assertEqual(doc["batches"][0]["entries"][0]["sha256"], hashlib.sha256(b"bundle").hexdigest())
        backups = list(self.root.glob(f"{self.journal.name}.corrupt.*.bak"))
        self.assertEqual([path.read_bytes() for path in backups], [b"{broken"])
        self.assertEqual(renamer.revert_bundle_renames(self.root).batch_id, two.batch_id)
        self.assertEqual(second.read_bytes(), b"other")
        self.assertFalse(first.exists())
        self.assertEqual(renamer.revert_bundle_renames(self.root, batch_id=one.batch_id).batch_id, one.batch_id)
        self.assertEqual(first.read_bytes(), b"bundle")
        self.assertFalse(self.journal.exists())

    def test_early_and_mid_loop_cancellation(self):
        first = self.put("a.unity3d")
        second = self.put("b.unity3d")
        event = threading.Event()
        event.set()
        with self.assertRaises(renamer.BundleRenameCancelled):
            renamer.apply_bundle_renames(self.root, mode="storydata", cancel_event=event)
        self.assertEqual(set(self.root.iterdir()), {first, second})
        event.clear()
        move = renamer.rename_no_clobber

        def move_and_cancel(source, destination):
            move(source, destination)
            event.set()

        with patch.object(renamer, "rename_no_clobber", side_effect=move_and_cancel):
            report = renamer.apply_bundle_renames(self.root, mode="storydata", cancel_event=event)
        self.assertEqual((report.outcome, report.counts), ("cancelled", {"renamed": 1}))
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())
        self.assertEqual(renamer.revert_bundle_renames(self.root).counts, {"reverted": 1})

    def test_posix_link_and_unlink_failures(self):
        source = self.put("raw.unity3d")
        dest = self.root / "storydata_raw.unity3d"
        fake_os = SimpleNamespace(name="posix", link=os.link, unlink=os.unlink)
        with (
            patch.object(renamer, "os", fake_os),
            patch.object(fake_os, "link", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            renamer.rename_no_clobber(source, dest)
        self.assertEqual(source.read_bytes(), b"bundle")
        self.assertFalse(dest.exists())
        with (
            patch.object(renamer, "os", fake_os),
            patch.object(fake_os, "unlink", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            renamer.rename_no_clobber(source, dest)
        self.assertEqual(source.read_bytes(), dest.read_bytes())
        self.assertTrue(source.samefile(dest))

    def test_partial_revert_reverse_order_and_pruning(self):
        for name in "abcdef":
            self.put(f"{name}.unity3d")
        renamer.apply_bundle_renames(self.root, mode="storydata")
        (self.root / "storydata_a.unity3d").unlink()
        self.put("b.unity3d", b"occupied")
        self.put("storydata_c.unity3d", b"edited")
        doc = json.loads(self.journal.read_bytes())
        bad = doc["batches"][0]["entries"][3]
        bad.update(source_rel="../d.unity3d", destination_rel="../storydata_d.unity3d")
        self.journal.write_text(json.dumps(doc), encoding="utf-8")
        report = renamer.revert_bundle_renames(self.root)
        self.assertEqual([row.status for row in report.items],
                         ["reverted", "reverted", "skipped_unsafe", "modified_skip", "collision", "missing"])
        self.assertEqual([row.source_rel for row in report.items[:2]], ["f.unity3d", "e.unity3d"])
        self.assertEqual((self.root / "b.unity3d").read_bytes(), b"occupied")
        self.assertEqual((self.root / "storydata_c.unity3d").read_bytes(), b"edited")
        self.assertEqual(json.loads(self.journal.read_bytes())["batches"][0]["entries"],
                         doc["batches"][0]["entries"][:4])


class BundleNamingCliTests(unittest.TestCase):
    def invoke(self, args, entrypoint=cli_main):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as exc:
            entrypoint(args)
        return exc.exception.code, stdout.getvalue(), stderr.getvalue()

    def test_usage_matrix(self):
        normalize = ["--normalize-bundle-names=."]
        revert = ["--revert-bundle-names=."]
        for args in (
            ["--apply"], ["--batch-id=x"], ["--bundle-family=storydata"], ["--normalize-bundle-names="],
            normalize + revert, revert + ["--bundle-family=auto"], normalize + ["--batch-id=x"],
            revert + ["--batch-id="], normalize * 2, normalize + ["--json", "--json"],
            normalize + ["--apply", "--apply"], normalize + ["--bundle-family=wrong"],
            *(normalize + [flag] for flag in ("--gui", "--cli", "--app-version", "--version=1")),
        ):
            with self.subTest(args=args):
                code, out, err = self.invoke(args, launcher.main)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("error:", err)

    def test_json_round_trip_errors_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "raw.unity3d"
            source.write_bytes(b"bundle")
            args = [f"--normalize-bundle-names={root}", "--bundle-family=storydata", "--json"]
            code, out, err = self.invoke(args, launcher.main)
            self.assertEqual((code, err), (0, ""))
            self.assertTrue(json.loads(out)["dry_run"])
            self.assertEqual(list(root.iterdir()), [source])
            code, out, err = self.invoke([*args, "--apply"])
            self.assertEqual((code, err), (0, ""))
            batch = json.loads(out)["batch_id"]
            undo = [f"--revert-bundle-names={root}", f"--batch-id={batch}", "--apply", "--json"]
            self.assertEqual(self.invoke(undo)[0], 0)
            self.assertEqual(source.read_bytes(), b"bundle")
            code, out, err = self.invoke(undo)
            self.assertEqual((code, json.loads(out)["outcome"], err), (1, "error", ""))
            with patch.object(renamer, "plan_bundle_renames", side_effect=renamer.BundleRenameCancelled):
                code, out, err = self.invoke(args)
            self.assertEqual((code, json.loads(out)["outcome"], err), (130, "cancelled", ""))
            with patch.object(launcher.importlib.util, "find_spec", return_value=None):
                code, out, err = self.invoke(undo, launcher.main)
            payload = json.loads(out)
            self.assertEqual((code, payload["batch_id"], payload["command"], err),
                             (1, batch, "revert_bundle_names", ""))
            self.assertIn("requests", payload["error"])

    def test_direct_imports_and_fresh_process_dispatch(self):
        for name in ("bundle_renamer", "local_bundle_reuse"):
            tree = ast.parse((REPO_ROOT / "src" / f"{name}.py").read_text(encoding="utf-8"))
            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imports.append(node.module or "")
                    if not node.module or node.module == "src":
                        imports.extend(alias.name for alias in node.names)
            forbidden = HEAVY_MODULES | {"gui", "requests"}
            self.assertFalse([item for item in imports
                              if any(item == mod or item.startswith(mod + ".") for mod in forbidden)])
        script = """
import sys
import src.bundle_renamer
import src.local_bundle_reuse
from priconne_asset_extractor import main
try:
    main(sys.argv[1:])
except SystemExit as exc:
    assert exc.code == 0, exc.code
assert not set(sys.modules).intersection({'tkinter', 'src.gui', 'UnityPy', 'PIL', 'pystray'})
"""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "raw.unity3d").write_bytes(b"bundle")
            for flag, count in (
                ("--normalize-bundle-names", "renamed"), ("--revert-bundle-names", "reverted"),
            ):
                args = [sys.executable, "-c", script, flag, tmp, "--json", "--apply"]
                if flag == "--normalize-bundle-names":
                    args.append("--bundle-family=storydata")
                process = subprocess.run(args, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
                self.assertEqual(process.returncode, 0, process.stderr)
                self.assertEqual(json.loads(process.stdout)["counts"], {count: 1})
