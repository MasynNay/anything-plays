import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from anything_plays.build_identity import make_identity
from tools.v331_full_inputs import BASELINES,input_gate,write_candidate_receipt,verify_notices
from tools.v331_shell_verify import SHELL_TARGETS
from tools.v331_candidate_set import TARGETS,verify_set

class FullInputTests(unittest.TestCase):
    def test_exact_inputs_and_tamper(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            target="linux-x64"
            baseline=root/BASELINES[target][0]
            baseline.write_bytes(b"b"*1048576)
            shell=root/SHELL_TARGETS[target]
            shell.write_bytes(b"s"*1048576)
            receipt=root/"SHELL-QA-RECEIPT.json"
            digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
            row={"format":"anything-plays-v331-mgba-shell-only","source_sha":"a"*40,
                 "target":target,"installer_filename":shell.name,"installer_sha256":digest(shell),
                 "identity":make_identity("v331_candidate"),"bundled_core_count":1,
                 "full_native_candidate":False,"installed_gui_verified":False,
                 "physical_hardware_certified":False,"public_release_approved":False}
            receipt.write_text(json.dumps(row))
            with patch.dict(BASELINES,{target:(baseline.name,digest(baseline))}):
                self.assertEqual(input_gate(target,baseline,shell,receipt,"a"*40),(baseline,shell))
                with self.assertRaises(ValueError):
                    input_gate(target,baseline,shell,receipt,"b"*40)
                shell.write_bytes(b"t"*1048576)
                with self.assertRaises(ValueError):
                    input_gate(target,baseline,shell,receipt,"a"*40)
                baseline.write_bytes(b"x"*1048576)
                with self.assertRaisesRegex(ValueError,"pinned"):
                    input_gate(target,baseline,shell,receipt,"a"*40)
    def test_original_notices_preserved_and_runtime_inventory_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            old=root/"original"
            new=root/"current"
            old.mkdir()
            new.mkdir()
            (old/"CORE-LICENSE.txt").write_text("original")
            (new/"CORE-LICENSE.txt").write_text("original")
            (old/"PYTHON_DISTRIBUTIONS.json").write_text("old")
            (new/"PYTHON_DISTRIBUTIONS.json").write_text("new")
            self.assertEqual(verify_notices(old,new),1)
            (new/"CORE-LICENSE.txt").write_text("modified")
            with self.assertRaises(ValueError):
                verify_notices(old,new)

    def test_four_target_receipts_match_existing_preflight(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for target,name in TARGETS.items():
                folder=root/target
                folder.mkdir()
                (folder/name).write_bytes(b"x"*12000)
                write_candidate_receipt(folder,target,"a"*40)
            self.assertEqual(len(verify_set(root,"a"*40)["targets"]),4)
            with self.assertRaises(FileExistsError):
                write_candidate_receipt(root/"linux-x64","linux-x64","a"*40)

if __name__=="__main__":
    unittest.main()
