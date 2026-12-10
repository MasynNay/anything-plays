"""Synthetic acceptance evidence; no native execution or release approval."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.v331_candidate_set import TARGETS
from tools.v331_full_inputs import write_candidate_receipt
from tools.v331_installed_set import REQUIRED, RECEIPT, verify_installed_set


class InstalledSetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.candidates, self.installed = root/"candidates", root/"installed"
        self.sha = "a"*40
        for index, (target, filename) in enumerate(TARGETS.items()):
            package = self.candidates/target
            package.mkdir(parents=True)
            (package/filename).write_bytes(bytes([index])*12000)
            candidate = write_candidate_receipt(package,target,self.sha)
            folder = self.installed/target
            folder.mkdir(parents=True)
            row = dict(REQUIRED,target=target,source_sha=self.sha,
                       installer_sha256=candidate["installer_sha256"])
            (folder/RECEIPT).write_text(json.dumps(row),encoding="utf-8")

    def verify(self):
        return verify_installed_set(self.candidates,self.installed,self.sha)

    def test_complete_exact_set(self):
        report = self.verify()
        self.assertTrue(report["installed_receipts_match_candidate_bytes"])
        self.assertFalse(report["stable_upgrade_verified"])
        self.assertFalse(report["public_release_approved"])
        self.assertEqual(len(report["targets"]),4)

    def test_missing_receipt_rejected(self):
        (self.installed/"linux-x64"/RECEIPT).unlink()
        with self.assertRaises(ValueError):
            self.verify()

    def test_false_or_forged_claims_rejected(self):
        p = self.installed/"linux-x64"/RECEIPT
        row = json.loads(p.read_text())
        for key, value in (("installer_sha256","0"*64),("source_sha","b"*40),
                           ("target","windows-x64"),("installed_gui_verified",False),
                           ("public_release_approved",True),("stable_upgrade_verified",True),
                           ("native_console_routes",18.0)):
            with self.subTest(key=key):
                p.write_text(json.dumps(dict(row,**{key:value})))
                with self.assertRaises(ValueError):
                    self.verify()
        p.write_text(json.dumps(row)[:-1]+',"target":"linux-x64"}')
        with self.assertRaises(ValueError):
            self.verify()

    def test_tampered_installer_rejected(self):
        (self.candidates/"linux-x64"/TARGETS["linux-x64"]).write_bytes(b"y"*12000)
        with self.assertRaises(ValueError):
            self.verify()


if __name__=="__main__":
    unittest.main()
