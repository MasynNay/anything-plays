import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from anything_plays.build_identity import make_identity
from tools.v331_candidate_set import TARGETS
from tools.v331_shell_verify import SHELL_TARGETS, check_flags, verify_shell

class ShellContractTests(unittest.TestCase):
    def test_conflicting_flags_rejected_before_packaging(self):
        env={"AP_V331_CANDIDATE":"1","AP_V30_MINIMAL_CORE_BUILD":"1"}
        self.assertTrue(check_flags(env))
        for flag in ("AP_V33_CANDIDATE","AP_V33_STABLE_CANDIDATE",
                     "AP_V30_APPROVED_RELEASE","AP_V31_FULL_TEST_CORES",
                     "AP_RELEASE_BUILD","AP_V30_TEST_CORES"):
            with self.subTest(flag=flag),self.assertRaises(ValueError):
                check_flags(dict(env,**{flag:"1"}))
    def test_shell_names_distinct_from_full_candidate_names(self):
        self.assertEqual(set(SHELL_TARGETS),set(TARGETS))
        self.assertFalse(set(SHELL_TARGETS.values())&set(TARGETS.values()))
    def test_all_four_shell_receipts_and_wrong_identity(self):
        for target,name in SHELL_TARGETS.items():
            with self.subTest(target=target),TemporaryDirectory() as tmp:
                root=Path(tmp)
                bundle=root/"bundle"
                mac=target.startswith("macos")
                cores=bundle/"Contents/Resources/cores" if mac else bundle/"cores"
                cores.mkdir(parents=True)
                suffix=".dylib" if mac else ".dll" if target.startswith("windows") else ".so"
                (cores/("mgba_libretro"+suffix)).write_bytes(b"test")
                marker=bundle/"v31_build_identity.json"
                marker.write_text(json.dumps(make_identity("v331_candidate")))
                installer=root/name
                installer.write_bytes(b"test"*3000)
                row=verify_shell(target,bundle,installer,"a"*40)
                self.assertFalse(row["full_native_candidate"])
                self.assertFalse(row["public_release_approved"])
                marker.write_text(json.dumps(make_identity("v33_candidate")))
                with self.assertRaises(ValueError):
                    verify_shell(target,bundle,installer,"a"*40)

if __name__=="__main__":
    unittest.main()
