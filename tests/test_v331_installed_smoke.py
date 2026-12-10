import tempfile
from pathlib import Path
import unittest
from tools.run_v331_installed_smoke import seed,verify,CANARIES,PRIVATE,TRUE_FIELDS
from tools.probe_v30_installed_desktop_window import STATUS

def report():
    return dict(schema_version=1,status=STATUS,passed=True,frozen_binary=True,
                actual_tk_window_started=True,actual_app_initialized=True,
                actual_tk_mainloop_ran=True,console_profile_count=18,
                initialized_system="gba",top_level_widgets=3,error=None,
                camera_hardware_tested=False,gameplay_hardware_tested=False,
                physical_qa_approved=False,public_distribution_approved=False,
                v331_native_console_routes=18,**dict.fromkeys(TRUE_FIELDS,True))

class InstalledSmokeTests(unittest.TestCase):
    def test_synthetic_home_and_complete_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            seed(home)
            (home/PRIVATE).mkdir(parents=True)
            result=verify(home,report(),"linux-x64")
            self.assertTrue(result["installed_gui_verified"])
            self.assertFalse(result["stable_upgrade_verified"])
            self.assertFalse(result["public_release_approved"])
            with self.assertRaises(ValueError):
                seed(home)

    def test_every_required_check_is_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            seed(home)
            (home/PRIVATE).mkdir(parents=True)
            for key in TRUE_FIELDS:
                with self.subTest(key=key),self.assertRaises(ValueError):
                    verify(home,dict(report(),**{key:False}),"linux-x64")

    def test_changed_stable_canary_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            seed(home)
            (home/PRIVATE).mkdir(parents=True)
            path=home/next(iter(CANARIES))
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(home,report(),"linux-x64")

if __name__=="__main__":
    unittest.main()
