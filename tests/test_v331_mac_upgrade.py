"""Synthetic bundle swaps and registration checks, without Apple utilities."""
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch
import json

from anything_plays.build_identity import make_identity
from tools.v331_mac_bundle import APP, BIN, NEW, OLD, RELEASE_ID, check_identity, manifest, require_ci
from tools.v331_mac_upgrade import exchange


class MacUpgradeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.active, self.incoming, self.backup = (root / name / APP for name in ("a", "b", "c"))
        self.backup.parent.mkdir()
        for folder, key in ((self.active, OLD), (self.incoming, NEW)):
            binary = folder/BIN
            binary.parent.mkdir(parents=True)
            binary.write_text(key)
            binary.chmod(0o755)
            identity = make_identity(key)
            (folder/"Contents/v31_build_identity.json").write_text(json.dumps(identity))
            info = dict(CFBundleIdentifier=RELEASE_ID, CFBundleExecutable="AnythingPlays",
                        CFBundleShortVersionString=identity["version"], CFBundleVersion=identity["version"],
                        NSCameraUsageDescription="Test")
            (folder/"Contents/Info.plist").write_bytes(plistlib.dumps(info))

    def test_round_trip_restores_byte_identical_app(self):
        before = manifest(self.active)
        exchange(self.active, self.incoming, self.backup)
        check_identity(self.active, NEW)
        self.assertNotEqual(before, manifest(self.active))
        exchange(self.active, self.backup, self.incoming)
        check_identity(self.active, OLD)
        self.assertEqual(before, manifest(self.active))

    def test_second_rename_failure_reinstates_previous_bundle(self):
        rename = Path.rename
        def fail(path, target):
            if path == self.incoming:
                raise OSError("synthetic failure")
            return rename(path, target)
        with patch.object(Path, "rename", fail), self.assertRaises(OSError):
            exchange(self.active, self.incoming, self.backup)
        check_identity(self.active, OLD)
        check_identity(self.incoming, NEW)

    def test_never_replace_retained_bundle(self):
        self.backup.mkdir()
        with self.assertRaises(ValueError):
            exchange(self.active, self.incoming, self.backup)
        check_identity(self.active, OLD)

    def test_invalid_bundle_and_wrong_channel(self):
        with self.assertRaises(ValueError):
            check_identity(self.incoming, OLD)
        plist = self.incoming/"Contents/Info.plist"
        info = plistlib.loads(plist.read_bytes())
        info["CFBundleIdentifier"] = "com.example.invalid"
        plist.write_bytes(plistlib.dumps(info))
        with self.assertRaises(ValueError):
            check_identity(self.incoming, NEW)

    def test_reject_escaping_framework_link(self):
        link = self.active/"Contents/link"
        try:
            link.symlink_to("MacOS/AnythingPlays")
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertIn("Contents/link", manifest(self.active))
        link.unlink()
        link.symlink_to("../../secret")
        with self.assertRaises(ValueError):
            manifest(self.active)

    def test_never_run_on_developer_home(self):
        with patch.dict("os.environ", {}, clear=True), self.assertRaises(ValueError):
            require_ci("macos-arm64", "a"*40)
