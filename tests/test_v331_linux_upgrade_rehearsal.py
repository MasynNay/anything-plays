import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from anything_plays.build_identity import make_identity
from anything_plays.v32_sram_fixture import ROM_FOLDER,ROM_NAME,OLD_SRAM,NEW_SRAM
from tools.write_v31_identity import choose_channel
from tools.v331_linux_upgrade_rehearsal import seed,verify_data,verify_upgrade_report,UPGRADE_FLAGS,SETTINGS

ENV={"AP_V331_STABLE_CANDIDATE":"1","AP_V30_MINIMAL_CORE_BUILD":"1",
     "AP_V331_UPGRADE_QA":"1","GITHUB_ACTIONS":"true","RUNNER_OS":"Linux"}

class UpgradeRehearsalTests(unittest.TestCase):
    def test_stable_identity_only_in_guarded_ci_build(self):
        channel=choose_channel(ENV)
        self.assertEqual(channel,"v331_stable_candidate")
        self.assertEqual(make_identity(channel)["settings_namespace"],"anything-plays-31")
        self.assertFalse(make_identity(channel)["public_release_approved"])
        for key,value in (("GITHUB_ACTIONS","false"),("RUNNER_OS","Windows"),
                          ("AP_V331_UPGRADE_QA","0"),("AP_V331_CANDIDATE","1"),
                          ("AP_RELEASE_BUILD","1"),("AP_V31_FULL_TEST_CORES","1")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                choose_channel(dict(ENV,**{key:value}))

    def test_seed_and_latest_sram_after_rollback(self):
        with TemporaryDirectory() as tmp:
            home=Path(tmp)
            seed(home)
            self.assertTrue(verify_data(home,OLD_SRAM))
            (home/ROM_FOLDER/ROM_NAME).with_suffix(".sav").write_bytes(NEW_SRAM)
            self.assertTrue(verify_data(home,NEW_SRAM))
            with self.assertRaises(ValueError):
                verify_data(home,OLD_SRAM)
            with self.assertRaises(ValueError):
                seed(home)

    def test_mappings_and_theme_cannot_disappear(self):
        with TemporaryDirectory() as tmp:
            home=Path(tmp)
            seed(home)
            prefs=home/SETTINGS/"preferences.json"
            original=prefs.read_bytes()
            prefs.write_text('{"theme":"Ocean Dark","volume":37,"system":"gba"}')
            with self.assertRaises(ValueError):
                verify_data(home,OLD_SRAM)
            prefs.write_bytes(original)
            (home/SETTINGS/"system_profiles.json").write_text("{}")
            with self.assertRaises(ValueError):
                verify_data(home,OLD_SRAM)

    def test_upgrade_report_requires_each_check(self):
        report=dict.fromkeys(UPGRADE_FLAGS,True)
        report["v331_stable_native_routes"]=18
        verify_upgrade_report(report)
        for key in UPGRADE_FLAGS:
            with self.subTest(key=key),self.assertRaises(ValueError):
                verify_upgrade_report(dict(report,**{key:False}))

if __name__=="__main__":
    unittest.main()
