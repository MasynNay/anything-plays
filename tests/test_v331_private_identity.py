"""Version-specific private 3.3.1 runtime boundaries; no hardware or native cores."""
import ctypes
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock
import unittest

from anything_plays import preview_storage, core_packs, libretro_save, libretro_state
from anything_plays.build_identity import make_identity, validate_identity, current_identity
from anything_plays.test_preferences import prepare_test_preferences
from tools.write_v31_identity import choose_channel, write_identity

CHANNEL="v331_candidate"
ENV={"AP_V331_CANDIDATE":"1","AP_V30_MINIMAL_CORE_BUILD":"1"}


class PrivateIdentityTests(unittest.TestCase):
    def test_exact_identity_and_exclusive_nonpublication_flag(self):
        value=make_identity(CHANNEL)
        self.assertEqual(value["version"],"3.3.1-qa")
        self.assertEqual(value["settings_namespace"],"anything-plays-331-candidate")
        self.assertFalse(value["public_release_approved"])
        self.assertEqual(choose_channel(ENV),CHANNEL)
        for flag in ("AP_V33_CANDIDATE","AP_V33_STABLE_CANDIDATE",
                     "AP_V31_RC2","AP_V311_CANDIDATE","AP_RELEASE_BUILD",
                     "AP_V30_APPROVED_RELEASE","AP_V30_TEST_CORES"):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                choose_channel(dict(ENV,**{flag:"1"}))
        with self.assertRaises(ValueError):
            validate_identity(dict(value,public_release_approved=True))
        with TemporaryDirectory() as tmp:
            marker=Path(tmp)/"identity.json"
            write_identity(marker,ENV)
            self.assertEqual(current_identity(marker),value)

    def test_preferences_no_import_and_old_settings_untouched(self):
        with TemporaryDirectory() as tmp:
            home=Path(tmp)
            for name in ("anything-plays-31","anything-plays-33-candidate",
                         "anything-plays-32-preview","fish-plays-pokemon-studio"):
                old=home/".config"/name
                old.mkdir(parents=True)
                (old/"preferences.json").write_bytes(b"old private data")
            dest=prepare_test_preferences(home,channel=CHANNEL)
            self.assertEqual(dest.parent.name,"anything-plays-331-candidate")
            self.assertFalse(dest.exists())
            dest.write_bytes(b"new")
            self.assertEqual(prepare_test_preferences(home,channel=CHANNEL).read_bytes(),b"new")
            self.assertEqual((home/".config/anything-plays-31/preferences.json").read_bytes(),b"old private data")

    def test_private_roots_and_sram_no_legacy_restore(self):
        with TemporaryDirectory() as tmp:
            home=Path(tmp)
            rom=home/"synthetic.gba"
            rom.with_suffix(".sav").write_bytes(b"OLD!")
            with patch("pathlib.Path.home",return_value=home), patch.dict(
                    os.environ,{"APPDATA":tmp,"LOCALAPPDATA":tmp,"XDG_DATA_HOME":tmp}), patch.object(
                    preview_storage,"current_identity",return_value=make_identity(CHANNEL)):
                self.assertEqual(preview_storage.private_candidate_scope(),"3.3.1-candidate")
                self.assertIn("anything-plays-331-candidate",str(preview_storage.preview_system_directory()))
                self.assertIn("3.3.1-candidate",str(core_packs.managed_core_root()))
                directory=libretro_save._user_save_directory()
                self.assertTrue("3.3.1" in str(directory))
                self.assertTrue(str(libretro_save.native_core_save_directory(rom,"gamecube")).startswith(str(directory)))
                self.assertTrue(str(libretro_state.state_file_path(rom,"ngp")).startswith(str(directory)))
                ram=ctypes.create_string_buffer(b"NEW!",4)
                save=libretro_save.SaveRAM(rom,lambda _:ctypes.addressof(ram),lambda _:4)
                save.restore()
                self.assertEqual(ram.raw,b"NEW!")
                self.assertTrue(str(save.path).startswith(str(directory)))
                save.persist()
                self.assertEqual(rom.with_suffix(".sav").read_bytes(),b"OLD!")

    def test_linked_private_preferences_and_system_rejected(self):
        with TemporaryDirectory() as tmp:
            home=Path(tmp)
            stable=home/".config"/"anything-plays-31"
            stable.mkdir(parents=True)
            private=home/".config"/"anything-plays-331-candidate"
            try:
                private.symlink_to(stable,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(ValueError):
                prepare_test_preferences(home,channel=CHANNEL)
            with patch.object(preview_storage,"current_identity",return_value=make_identity(CHANNEL)):
                with self.assertRaises(ValueError):
                    preview_storage.preview_system_directory(home)

    def test_ordinary_native_system_directory_is_private(self):
        from anything_plays.gba_emulator import CoreSession
        with TemporaryDirectory() as tmp:
            home=Path(tmp)
            session=CoreSession.__new__(CoreSession)
            session.system="gba"
            with patch("pathlib.Path.home",return_value=home), patch.object(
                    preview_storage,"current_identity",return_value=make_identity(CHANNEL)):
                folder=Path(os.fsdecode(session._make_system_directory().value))
                self.assertEqual(folder,home/".config/anything-plays-331-candidate/libretro-system")
                self.assertTrue(folder.is_dir())
                self.assertFalse((home/".config/anything-plays").exists())

    def test_auto_update_is_paused(self):
        from anything_plays.ui_updates import UpdatesMixin
        app=Mock()
        app._closing=False
        with patch("anything_plays.build_identity.current_identity",return_value=make_identity(CHANNEL)):
            UpdatesMixin.schedule_emulator_update_checks(app)
        app.check_emulator_updates.assert_not_called()
        app.root.after.assert_not_called()


if __name__=="__main__":
    unittest.main()
