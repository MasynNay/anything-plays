"""Synthetic contract tests. Actual native execution runs in installer CI."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import v331_migration_set as gate
from tools import v331_native_save as native

REV = "c"*40


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def setup_reports(folder, target):
    folder.mkdir()
    common = dict(target=target, source_sha=REV, baseline_sha256=gate.BASELINES[target][1])
    if target == "linux-x64":
        report = dict(common, format="anything-plays-v331-linux-dpkg-upgrade-rehearsal",
                      installer_sha256=sha(target), shell_sha256=sha("shell"),
                      installer="anything-plays-31_3.3.1~upgradeqa1_amd64.deb",
                      native_core_count=11, console_profile_count=18, dpkg_root="disposable-unprivileged",
                      configured_versions=["3.3.0","3.3.1~upgradeqa1","3.3.0"],
                      **dict.fromkeys(gate.POSITIVE,True), **dict.fromkeys(gate.NEGATIVE,False))
    else:
        report = dict(common, candidate_sha256=sha(target), console_routes=18,
                      candidate_sram_roundtrip=True, latest_progress_preserved=True,
                      old_emulator_read_verified=False, physical_hardware_certified=False,
                      real_user_migration_verified=False, public_release_approved=False,
                      redistribution_approved=False)
        if target.startswith("mac"):
            report.update(format="ap-mac-upgrade-v1", native_cores=11, launches=3,
                          versions=["3.3.0","3.3.1","3.3.0"], signature_checked=True,
                          retained_bundle_verified=True, notarized=False,
                          baseline_entries=1024, candidate_entries=1025)
        else:
            report.update(format="ap-331-inno-upgrade-v1", native_core_count=11,
                          installed_versions=["3.3.0","3.3.1","3.3.0"], same_directory_upgrade=True,
                          registration_verified=True, complete_payload_matched=True, frozen_startups=3,
                          final_uninstall_verified=True, rollback_method="uninstall-and-reinstall",
                          in_place_downgrade_tested=False, baseline_files=2048, candidate_files=2049)
    names = sorted(k+"_libretro"+gate.EXTENSIONS[target] for k in gate.FAMILIES)
    links = dict(schema="anything-plays-v33-native-link-qa", status=gate.STATUS, target=target,
                 native_cores_checked=11, all_core_abi_symbols_loadable=True, physical_gameplay_tested=False,
                 gamecube_gpu_audio_tested=False, camera_or_controller_tested=False,
                 redistribution_approved=False, public_release_approved=False,
                 cores=[dict(core=name, abi_symbols_loadable=True) for name in names])
    saves = dict(format="ap-native-save-v1", target=target, previous_sha=native.PREVIOUS, source_sha=REV,
                 installer_sha256=sha(target), cores={name:sha(name) for name in names},
                 phases=native.PHASES, cases=native.CASES, frozen_gui_gameplay=False,
                 physical_device_tested=False)
    notices = dict(target=target, source_sha=REV, installer_sha256=sha(target),
                   candidate_inventory=dict(packages={"pygame-ce":"2.5.8"},
                                            runtime={"sdl":sha("sdl")}, notices={"notice":sha("notice")}),
                   changed_since_330=dict(packages=[],notices=[],runtime=[]),
                   full_dependency_review_complete=False,redistribution_approved=False)
    (folder/"notice-review.json").write_text(json.dumps(notices))
    for key, data in [(gate.FILES[target],report),("native-link-receipt.json",links),("native-save.json",saves)]:
        (folder/key).write_text(json.dumps(data),encoding="utf-8")


class Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for target in gate.BASELINES:
            setup_reports(self.root/("migration-"+target),target)

    def test_cartridges_and_checkpoints(self):
        for system, size, flag in (("gb",8192,2),("gbc",32768,3)):
            data = native.cartridge(system)
            self.assertEqual(len(data),32768)
            self.assertEqual(data[0x147:0x14a],bytes([3,0,flag]))
            self.assertEqual((sum(data[0x134:0x14e])+25)%256,0)
            self.assertEqual((sum(data[:0x14e])+sum(data[0x150:]))%65536,int.from_bytes(data[0x14e:0x150],"big"))
            saves = {native.expected(system,i) for i in range(5)}
            self.assertEqual(len(saves),5)
            self.assertEqual({len(b) for b in saves},{size})

    def test_complete_set_never_approves_a_release(self):
        result = gate.verify(self.root, REV)
        self.assertEqual(result["installed_mgba_sessions"],32)
        self.assertIs(result["public_release_approved"],False)

    def test_mixed_source_or_candidate_and_incomplete_restarts(self):
        for target in gate.BASELINES:
            path = self.root/("migration-"+target)/"native-save.json"
            original = json.loads(path.read_bytes())
            for changes in [dict(source_sha="e"*40),dict(previous_sha=REV),dict(installer_sha256=sha("other")),
                            dict(phases=native.PHASES[:-1]),dict(cores={}),dict(physical_device_tested=0),
                            dict(frozen_gui_gameplay=True),dict(extra="unexpected")]:
                path.write_text(json.dumps(dict(original,**changes)))
                with self.subTest(target=target,changes=changes), self.assertRaises(ValueError):
                    gate.verify(self.root,REV)
            path.write_text(json.dumps(original))

    def test_incomplete_or_overstated_platform_evidence(self):
        for target in gate.BASELINES:
            folder = self.root/("migration-"+target)
            for file in [gate.FILES[target],"native-link-receipt.json","notice-review.json"]:
                path = folder/file
                data = json.loads(path.read_bytes())
                for field in ["public_release_approved","redistribution_approved"]:
                    path.write_text(json.dumps(dict(data,**{field:True})))
                    with self.assertRaises(ValueError):
                        gate.verify(self.root,REV)
                path.write_text(json.dumps(data))
        (self.root/"migration-windows-x64"/"native-save.json").unlink()
        with self.assertRaises(ValueError):
            gate.verify(self.root,REV)

    def test_duplicate_key_fails(self):
        path = self.root/"migration-macos-arm64"/"upgrade.json"
        path.write_text('{"launches":3,'+path.read_text()[1:])
        with self.assertRaises(ValueError):
            gate.verify(self.root,REV)
