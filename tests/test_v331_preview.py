import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from anything_plays import build_identity, core_packs, field_build, libretro_save, preview_storage
from anything_plays.test_preferences import prepare_test_preferences
from anything_plays.ui_updates import UpdatesMixin


class PreviewTests(unittest.TestCase):
    def test_isolated_beside_stable_and_field_qa(self):
        with TemporaryDirectory() as d:
            home = Path(d)
            rom = home / "example.gb"
            rom.with_suffix(".sav").write_bytes(b"old")
            with patch.object(Path, "home", return_value=home), patch.dict(
                    os.environ, APPDATA=d, LOCALAPPDATA=d, XDG_DATA_HOME=d):
                channels = ["v331_candidate", "v331_preview", "v33_stable_candidate"]
                for host in ("linux", "darwin", "win32"):
                    roots = []
                    for channel in channels:
                        marker = home / "identity.json"
                        marker.write_text(json.dumps(build_identity.make_identity(channel)))
                        with patch.object(build_identity, "embedded_identity_path", return_value=marker), patch.object(
                                sys, "platform", host):
                            prefs = prepare_test_preferences()
                            roots.append((prefs, libretro_save._user_save_directory(), core_packs.managed_core_root()))
                            if channel != "v331_preview":
                                prefs.write_bytes(b"{}")
                                continue
                            self.assertFalse(prefs.exists())
                            self.assertEqual(preview_storage.private_candidate_scope(), "3.3.1-preview")
                            self.assertEqual(preview_storage.preview_system_directory().parent, prefs.parent)
                            self.assertEqual(libretro_save.native_core_save_directory(rom, "gamecube").is_relative_to(
                                roots[-1][1]), True)
                            app = Mock(_closing=False)
                            UpdatesMixin.schedule_emulator_update_checks(app)
                            app.check_emulator_updates.assert_not_called()
                    for column in zip(*roots):
                        self.assertEqual(len(set(column)), 3)
            self.assertEqual(rom.with_suffix(".sav").read_bytes(), b"old")

    def test_missing_or_private_field_marker_rejected(self):
        with TemporaryDirectory() as d, patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "executable", str(Path(d) / "app")), patch.object(sys, "platform", "linux"), patch.object(
                field_build.platform, "machine", return_value="x86_64"), patch.object(
                field_build, "current_identity", return_value=build_identity.make_identity("v331_preview")):
            marker = Path(d) / field_build.MARKER
            with self.assertRaises(ValueError):
                field_build.installed_build()
            data = field_build.identity("linux-x64", "a"*40, "123", "1")
            marker.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                field_build.installed_build()
            data["version"] = field_build.PREVIEW
            marker.write_text(json.dumps(data))
            self.assertEqual(field_build.installed_build(), data)
