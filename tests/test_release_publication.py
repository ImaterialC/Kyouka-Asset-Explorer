import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


folder = Path(__file__).resolve().parents[1] / ".github" / "release"
spec = importlib.util.spec_from_file_location("kyouka_release", folder / "release.py")
release = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, GITHUB_REPOSITORY="owner/project"), patch.object(
    sys, "path", [str(folder), *sys.path]
):
    spec.loader.exec_module(release)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        exe = Path(directory.name) / "Kyouka.exe"
        exe.write_bytes(b"exe")
        self.enterContext(patch.object(release, "EXE", exe))
        self.state = dict(tag="v1.1.1", sha="abc", size=3, digest=release.digest(exe),
                          text="Hello\n\nNotes", source="source")
        self.asset = dict(id=9, name=exe.name, size=3, browser_download_url="untagged-123/Kyouka.exe")
        self.draft = dict(id=7, draft=True, tag_name="v1.1.1", target_commitish="abc", assets=[self.asset])

    @patch.object(release, "run", return_value="")
    @patch.object(release, "api")
    def test_publish_by_id_without_list_lookup(self, api, run):
        url = release.WEB + "/releases/download/v1.1.1/Kyouka.exe"
        public = dict(self.draft, draft=False, html_url="page",
                      assets=[dict(self.asset, browser_download_url=url)])
        api.side_effect = [dict(self.draft, assets=[]), self.draft, public, {"object": {"sha": "abc"}}]
        self.enterContext(patch.dict(os.environ, GH_TOKEN="test"))
        connection = self.enterContext(patch.object(release.http.client, "HTTPSConnection")).return_value
        connection.getresponse.return_value.status = 201
        with patch.object(release.subprocess, "run", side_effect=self.download) as download:
            release.publish(None, self.state, False)
        self.assertEqual(download.call_count, 2)
        self.assertIn("/releases/7/assets?name=Kyouka.exe", connection.request.call_args.args[1])
        self.assertEqual(api.call_args_list[0].kwargs["method"], "POST")

    @staticmethod
    def download(command, *, stdout, check):
        stdout.write(b"exe")

    def test_temporary_link_rejected_after_publication(self):
        with patch.object(release.subprocess, "run", side_effect=self.download):
            with self.assertRaisesRegex(ValueError, "public download URL"):
                release.verify_asset(dict(self.draft, draft=False), self.state)

    def test_corrupt_draft_stops_before_promotion(self):
        with patch.object(release.subprocess, "run", side_effect=self.download):
            with self.assertRaisesRegex(ValueError, "checksum"):
                release.verify_asset(self.draft, dict(self.state, digest="bad"))

    def test_sent_debut_is_never_resent(self):
        with patch.object(release, "send") as send:
            release.announce({"draft": False}, {"tag": "v1.1.0", "status": "sent"}, "")
            send.assert_not_called()
