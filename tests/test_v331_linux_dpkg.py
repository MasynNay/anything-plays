"""Tiny real DEBs exercise the upgrade runner without installing on the host."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools.v331_dpkg import DpkgRehearsal, PACKAGE, PROGRAM, DESKTOP, LAUNCHER, ICON, VERSIONS


@unittest.skipUnless(sys.platform == "linux" and shutil.which("dpkg-deb")
                     and os.geteuid() != 0 and os.uname().machine == "x86_64",
                     "requires unprivileged amd64 Linux with dpkg")
class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.active = self.base / "private"
        self.db = DpkgRehearsal(self.active, b"")

    def package(self, index, *, script=False, depends=False, broken=False):
        version = VERSIONS[index]
        root = self.base / str(index)
        control = root / "DEBIAN"
        control.mkdir(parents=True)
        (control / "control").write_text(
            f"Package: {PACKAGE}\nVersion: {version}\nArchitecture: amd64\n"
            "Maintainer: Example <qa@example.org>\nDescription: fixture\n"
            + ("Depends: ap-missing-dependency\n" if depends else ""))
        if script:
            (control / "postinst").write_text("#!/bin/sh\nexit 1\n")
            (control / "postinst").chmod(0o755)
        for key, data in ((PROGRAM, version), (LAUNCHER, f"exec /{PROGRAM}"),
                          (ICON, "image"), (DESKTOP, "Exec=" + ("wrong" if broken else PACKAGE))):
            file = root / key
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(data)
            file.chmod(0o755)
        (root / PROGRAM.parent / f"exclusive-{index}").write_text("remove on transition")
        package = root.with_suffix(".deb")
        subprocess.run(["dpkg-deb", "--build", root, package],
                       check=True, stdout=subprocess.DEVNULL)
        return package, root

    def test_real_upgrade_rollback_and_purge_in_one_database(self):
        old = self.package(0)
        new = self.package(1)
        self.db.install(*old)
        self.db.install(*new)
        self.db.install(*old)
        self.db.purge()

    def test_wrong_order_and_early_purge_blocked(self):
        with self.assertRaises(ValueError):
            self.db.install(*self.package(1))
        with self.assertRaises(ValueError):
            self.db.purge()

    def test_refuse_existing_root(self):
        with self.assertRaises(FileExistsError):
            DpkgRehearsal(self.active, b"")

    def test_refuse_maintainer_scripts_before_install(self):
        with self.assertRaisesRegex(ValueError, "script-free"):
            self.db.install(*self.package(0, script=True))
        self.assertFalse((self.active / PROGRAM).exists())

    def test_unsatisfied_dependency_is_fatal(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.db.install(*self.package(0, depends=True))
        self.assertEqual(self.db.versions, [])

    def test_broken_launcher_rejected(self):
        with self.assertRaisesRegex(ValueError, "route"):
            self.db.install(*self.package(0, broken=True))

    def test_residual_files_detected(self):
        self.db.install(*self.package(0))
        (self.active / PROGRAM.parent / "untracked").write_text("stale")
        with self.assertRaisesRegex(ValueError, "payload"):
            self.db.install(*self.package(1))


class EvidenceTests(unittest.TestCase):
    def test_exact_bytes_flags_types_order_and_scope(self):
        import hashlib
        import json
        from unittest.mock import patch
        from tools import verify_v331_dpkg as evidence

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for folder in ("baseline", "release", "upgrade-qa"):
                (base / folder).mkdir()
            revision = "a" * 40
            installer = "anything-plays-31_3.3.1~upgradeqa1_amd64.deb"
            candidate = base / "upgrade-qa" / installer
            receipt = candidate.parent / "UPGRADE-REHEARSAL-RECEIPT.json"
            hashes = []
            for i, path in enumerate((base / "baseline/old.deb",
                                      base / "release/anything-plays-31_3.3.1~upgradeshell1_amd64.deb",
                                      candidate)):
                data = bytes([i]) * 12000
                path.write_bytes(data)
                hashes.append(hashlib.sha256(data).hexdigest())
            record = dict(format="anything-plays-v331-linux-dpkg-upgrade-rehearsal",
                          source_sha=revision, target="linux-x64", native_core_count=11,
                          console_profile_count=18, installer=installer, baseline_sha256=hashes[0],
                          shell_sha256=hashes[1], installer_sha256=hashes[2],
                          dpkg_root="disposable-unprivileged", configured_versions=list(VERSIONS),
                          **dict.fromkeys(evidence.POSITIVE, True), **dict.fromkeys(evidence.NEGATIVE, False))
            with patch.dict(evidence.BASELINES, {"linux-x64": ("old.deb", hashes[0])}):
                receipt.write_text(json.dumps(record))
                evidence.verify(base, revision)
                for change in ({"source_sha": "b"*40}, {"configured_versions": VERSIONS[:2]},
                               {"later_sram_preserved_after_purge": 1}, {"public_release_approved": True},
                               {"extra": True}, {"physical_hardware_certified": 0}):
                    receipt.write_text(json.dumps(dict(record, **change)))
                    with self.subTest(change=change), self.assertRaises(ValueError):
                        evidence.verify(base, revision)
                receipt.write_text(json.dumps(record))
                candidate.write_bytes(b"x"*12000)
                with self.assertRaises(ValueError):
                    evidence.verify(base, revision)
