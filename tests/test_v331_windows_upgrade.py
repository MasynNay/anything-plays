"""Synthetic Windows transition checks. No setup process runs from this suite."""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import v331_inno as inno, v331_windows_upgrade as upgrade, verify_v331_inno as evidence
from tools.build_v331_inno import check_environment

FLAGS = dict(AP_RELEASE_BUILD="0", AP_V30_APPROVED_RELEASE="0", AP_V331_UPGRADE_QA="1", AP_V331_INNO_QA="1",
             AP_V30_MINIMAL_CORE_BUILD="1", GITHUB_ACTIONS="true", RUNNER_OS="Windows",
             RUNNER_ARCH="X64", RUNNER_ENVIRONMENT="github-hosted", GITHUB_EVENT_NAME="pull_request",
             GITHUB_REPOSITORY="MasynNay/anything-plays", GITHUB_HEAD_REF="feature/v331-windows-inno-rollback")


class WindowsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_isolated_exact_branch_and_runner(self):
        check_environment(FLAGS)
        for key in FLAGS:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_environment({k:v for k,v in FLAGS.items() if k != key})
        for key in ("AP_V331_STABLE_CANDIDATE", "AP_V331_CANDIDATE", "AP_RELEASE_BUILD", "AP_V30_APPROVED_RELEASE",
                    "AP_V31_FULL_TEST_CORES", "AP_V21_DEVELOPER_EXTERNAL"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_environment(dict(FLAGS, **{key:"1"}))

    def test_unexpected_registration_or_version_refused(self):
        for name in (inno.UNINSTALL, "unins000.dat"):
            (self.root/name).write_bytes(b"fixture")
        entry = dict(DisplayVersion="3.3.1", InstallLocation=str(self.root),
                     UninstallString=f'"{self.root/inno.UNINSTALL}"')
        inno.check_registration(entry, self.root, "3.3.1")
        for change in (dict(DisplayVersion="3.3.0"), dict(InstallLocation=str(self.root.parent)),
                       dict(UninstallString=str(self.root.parent/inno.UNINSTALL))):
            with self.assertRaises(ValueError):
                inno.check_registration(dict(entry, **change), self.root, "3.3.1")

    @patch("tools.v331_inno.subprocess.run")
    def test_never_launch_over_existing_install_or_unverified_bytes(self, execute):
        setup = self.root/"setup.exe"
        setup.write_bytes(b"x"*12000)
        with patch.object(inno, "registration", return_value={"existing":True}):
            with self.assertRaises(ValueError):
                inno.install(setup, inno.sha256(setup), self.root/"app", self.root/"log", "3.3.0")
        with patch.object(inno, "registration", return_value=None):
            with self.assertRaises(ValueError):
                inno.install(setup, "f"*64, self.root/"app", self.root/"log", "3.3.0")
        execute.assert_not_called()

    def test_check_added_missing_and_changed_runtime_files(self):
        exe = self.root/inno.EXE
        exe.write_bytes(b"old")
        (self.root/inno.UNINSTALL).touch()
        expected = inno.manifest(self.root, installed=True)
        self.assertEqual(set(expected), {inno.EXE})
        for altered in ({}, {**expected, "leftover.dll":"extra"}, {inno.EXE:"changed"}):
            with self.assertRaises(ValueError):
                inno.compare(altered, expected)

    def exercise(self, *, lose=False):
        root = self.root
        for directory in ("release", "baseline", "windows-evidence", "shell", "sandbox"):
            (root/directory).mkdir()
        old = root/"baseline/old.exe"
        old.write_bytes(b"a"*12000)
        setup = root/"release"/upgrade.SETUP
        expected = root/"shell"
        (expected/inno.EXE).write_bytes(b"new")
        for i in range(11):
            (expected/f"{i}.dll").touch()
        events = []

        def install(package, digest, app, log, version, **kwargs):
            events.append(version)
            app.mkdir(exist_ok=True)
            shutil.copytree(expected, app, dirs_exist_ok=True)
            if package == old:
                (app/inno.EXE).write_bytes(b"old")

        def remove(app, version, digest):
            shutil.rmtree(app)
            if lose and version == "3.3.1":
                save = app.parent/"Test Profile"/upgrade.ROM_FOLDER/upgrade.ROM_NAME
                save.with_suffix(".sav").write_bytes(upgrade.NEW_SRAM)

        def launch(app, home, label, channel):
            if channel == upgrade.NEW:
                (home/upgrade.ROM_FOLDER/upgrade.ROM_NAME).with_suffix(".sav").write_bytes(upgrade.NEW_SRAM)

        def assemble(*args):
            setup.write_bytes(b"b"*12000)
            return inno.sha256(setup)

        with (patch.object(inno, "install", install), patch.object(inno, "uninstall", remove),
              patch.object(upgrade, "launch", launch), patch.object(upgrade, "assemble", assemble),
              patch.object(upgrade, "verify_linkage"),
              patch.object(upgrade, "NativeSaves", autospec=True) as native):
            record = upgrade.rehearse(root/"sandbox", old, inno.sha256(old), expected,
                                       setup, root/"windows-evidence")
        checks = native.return_value.check.call_args_list
        self.assertEqual([call.args[1] for call in checks], ["baseline", "upgrade", "rollback", "restart"])
        for call in checks:
            self.assertEqual(call.args[0], root/"sandbox"/"Anything Plays 3.1"/"cores")
        native.return_value.finish.assert_called_once_with(root/"windows-evidence", inno.sha256(setup))
        self.assertEqual(events, ["3.3.0", "3.3.1", "3.3.0"])
        return record

    def test_reverting_to_candidate_snapshot_is_a_failure(self):
        with self.assertRaisesRegex(ValueError, "semantics"):
            self.exercise(lose=True)

    def test_rehearsal_and_independent_evidence_guard(self):
        record = self.exercise()
        sha = "e"*40
        record.update(format="ap-331-inno-upgrade-v1", target=upgrade.TARGET, source_sha=sha)
        folder = self.root/"windows-evidence"
        native = dict(target=upgrade.TARGET, native_cores_checked=11,
                      all_core_abi_symbols_loadable=True, public_release_approved=False,
                      redistribution_approved=False, cores=[
                          dict(core=f"core{i}_libretro.dll", abi_symbols_loadable=True) for i in range(11)])
        (folder/"native-link-receipt.json").write_text(json.dumps(native))
        path = folder/"inno.json"
        with patch.dict(evidence.BASELINES, {upgrade.TARGET:("old.exe", record["baseline_sha256"])}):
            path.write_text(json.dumps(record))
            evidence.verify(self.root, sha)
            for change in (dict(source_sha="b"*40), dict(public_release_approved=True),
                           dict(in_place_downgrade_tested=True), dict(candidate_sram_roundtrip=1),
                           dict(latest_progress_preserved=False), dict(candidate_sha256="a"*64)):
                path.write_text(json.dumps(dict(record, **change)))
                with self.subTest(change=change), self.assertRaises(ValueError):
                    evidence.verify(self.root, sha)
            path.write_text(json.dumps(record))
            native["cores"][-1] = native["cores"][0]
            (folder/"native-link-receipt.json").write_text(json.dumps(native))
            with self.assertRaises(ValueError):
                evidence.verify(self.root, sha)
