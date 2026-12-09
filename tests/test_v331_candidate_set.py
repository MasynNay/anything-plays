"""Synthetic receipts and bytes, never actual games, packages or devices."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.v331_candidate_set import (
    TARGETS, VERSION, CHANNEL, NAMESPACE, FORMAT, RECEIPT,
    MAX_RECEIPT_BYTES, verify_set,
)

SHA="a"*40


class CandidateSetTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for target,name in TARGETS.items():
            folder=self.root/target
            folder.mkdir()
            payload=(target.encode()+b"synthetic bytes")*1000
            (folder/name).write_bytes(payload)
            row=dict(format=FORMAT,schema_version=1,target=target,source_sha=SHA,
                version=VERSION,channel=CHANNEL,settings_namespace=NAMESPACE,
                installer_filename=name,native_core_count=11,console_profile_count=18,
                public_release_approved=False,redistribution_approved=False,
                physical_hardware_certified=False,installer_bytes=len(payload),
                installer_sha256=hashlib.sha256(payload).hexdigest())
            (folder/RECEIPT).write_text(json.dumps(row),encoding="utf-8")

    def receipt(self,target="linux-x64"):
        return self.root/target/RECEIPT

    def test_complete_exact_set_reports_only_bytes_and_claimed_scope(self):
        r=verify_set(self.root,SHA)
        self.assertEqual({x["target"] for x in r["targets"]},set(TARGETS))
        self.assertEqual(r["status"],"RECEIPT_AND_BYTES_MATCH_ONLY")
        for key in ("receipt_provenance_authenticated","installed_identity_verified",
                    "physical_hardware_certified","redistribution_approved",
                    "public_release_approved"):
            self.assertIs(r[key],False)

    def test_wrong_version_source_target_or_scope_rejected(self):
        path=self.receipt()
        original=path.read_text()
        for key,value in (("version","3.3.0"),("source_sha","b"*40),
            ("target","macos-x64"),("settings_namespace","anything-plays-31"),
            ("channel","v33_candidate"),("native_core_count",1),
            ("console_profile_count",True),("public_release_approved",True),
            ("redistribution_approved",True),("physical_hardware_certified",True),
            ("schema_version",True),("installer_filename","../other.exe"),
            ("installer_bytes",True),("extra","private")):
            with self.subTest(field=key):
                row=json.loads(original)
                row[key]=value
                path.write_text(json.dumps(row))
                with self.assertRaises(ValueError):
                    verify_set(self.root,SHA)

    def test_missing_or_extra_platform_rejected(self):
        folder=self.root/"macos-arm64"
        folder.rename(self.root/"wrong")
        with self.assertRaises(ValueError):
            verify_set(self.root,SHA)

    def test_old_or_extra_installer_rejected(self):
        folder=self.root/"linux-x64"
        (folder/"anything-plays-33-candidate_3.3.0~qa1_amd64.deb").write_bytes(b"x")
        with self.assertRaises(ValueError):
            verify_set(self.root,SHA)

    def test_same_size_tampering_rejected(self):
        path=self.root/"windows-x64"/TARGETS["windows-x64"]
        data=bytearray(path.read_bytes())
        data[0]^=1
        path.write_bytes(data)
        with self.assertRaisesRegex(ValueError,"bytes do not match"):
            verify_set(self.root,SHA)

    def test_malformed_duplicate_and_oversized_receipts_rejected(self):
        p=self.receipt()
        for data in (b"invalid",b"x"*(MAX_RECEIPT_BYTES+1),
                     b'{"target":"linux-x64","target":"linux-x64"}'):
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                verify_set(self.root,SHA)

    def test_linked_receipt_or_installer_rejected(self):
        p=self.receipt()
        with TemporaryDirectory() as tmp:
            external=Path(tmp)/"receipt.json"
            external.write_bytes(p.read_bytes())
            p.unlink()
            try:
                p.symlink_to(external)
            except (OSError,NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(ValueError):
                verify_set(self.root,SHA)

    def test_full_source_sha_required(self):
        for sha in ("a"*7,"A"*40,"not a commit",None):
            with self.assertRaises(ValueError):
                verify_set(self.root,sha)


if __name__=="__main__":
    unittest.main()
