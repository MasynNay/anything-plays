import tempfile
from pathlib import Path
import unittest
from tools.run_v331_installed_smoke import seed,verify,CANARIES,PRIVATE,TRUE_FIELDS
from tools.probe_v30_installed_desktop_window import STATUS
from anything_plays.v331_installed_smoke import verify_native_routes
from anything_plays.systems import SYSTEMS

def report():
    return dict(schema_version=1,status=STATUS,passed=True,frozen_binary=True,
                actual_tk_window_started=True,actual_app_initialized=True,
                actual_tk_mainloop_ran=True,console_profile_count=18,
                initialized_system="gba",top_level_widgets=3,error=None,
                camera_hardware_tested=False,gameplay_hardware_tested=False,
                physical_qa_approved=False,public_distribution_approved=False,
                v331_native_console_routes=18,**dict.fromkeys(TRUE_FIELDS,True))

class InstalledSmokeTests(unittest.TestCase):
    def test_all_console_routes_use_embedded_resolver_and_packaged_files(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "cores"
            root.mkdir()
            aliases = {"n64": "parallel_n64", "gamecube": "dolphin",
                       "snes": "supafaust", "genesis": "blastem",
                       "mastersystem": "blastem", "gamegear": "blastem",
                       "sg1000": "blastem", "atari2600": "tia"}
            routes = {}
            for key, system in SYSTEMS.items():
                path = root / (aliases.get(key, system.core) + "_libretro.test")
                path.write_bytes(b"synthetic")
                routes[key] = path
            calls = []
            emulator = SimpleNamespace(system=None)
            def find():
                calls.append(emulator.system)
                return routes.get(emulator.system)
            emulator.find_system_core = find
            self.assertEqual(verify_native_routes(SYSTEMS, emulator, root), 18)
            self.assertEqual(calls, list(SYSTEMS))
            self.assertEqual(routes["n64"].name, "parallel_n64_libretro.test")
            # Missing routes must identify the actual console, not a path.
            routes["n64"] = None
            with self.assertRaisesRegex(RuntimeError, "n64"):
                verify_native_routes(SYSTEMS, emulator, root)
            outside = Path(d) / "external_libretro.test"
            outside.write_bytes(b"not bundled")
            routes["n64"] = outside
            with self.assertRaisesRegex(RuntimeError, "n64"):
                verify_native_routes(SYSTEMS, emulator, root)
            # A false-positive resolver that maps all consoles to one core fails.
            routes = dict.fromkeys(SYSTEMS, routes["gba"])
            with self.assertRaisesRegex(RuntimeError, "11 native"):
                verify_native_routes(SYSTEMS, emulator, root)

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
