"""Offline SRAM restore: immutable plan, rollback and fault injection."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from anything_plays import save_recovery as recovery
from anything_plays import save_restore as restore


class RestoreTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.rom=self.root/"game.gba"
        self.rom.write_bytes(b"ROM")
        self.target=self.rom.with_suffix(".sav")
        self.user=self.root/"user"/"game.sav"
        self.packet=self.root/"backup.apsave"
        self.rollback=self.root/"rollback.apsave"
        for name,value in (("_fallback_path",lambda _p:self.user),
                           ("_checked_native_save_path",lambda p:p),
                           ("private_candidate_scope",lambda:None)):
            mock=patch.object(recovery,name,side_effect=value)
            mock.start()
            self.addCleanup(mock.stop)
        self.target.write_bytes(b"backup!")
        recovery.create_backup(self.rom,"gba","adjacent",self.packet)
        self.target.write_bytes(b"current")

    def assess(self):
        return restore.assess_restore(self.rom,"gba",self.packet)

    def plan(self):
        result=self.assess()
        self.assertEqual(result.status,"eligible",result.detail)
        self.assertIsNotNone(result.plan)
        return result.plan

    def apply(self,plan=None,ready=lambda:True):
        return restore.execute_reviewed_restore(plan or self.plan(),self.rollback,ready=ready)

    def unchanged(self):
        self.assertEqual(self.target.read_bytes(),b"current")
        self.assertEqual(list(self.root.glob(".ap-restore-*.tmp")),[])

    def test_readiness_is_read_only_and_identifies_exact_target(self):
        before={p:p.read_bytes() for p in (self.rom,self.target,self.packet)}
        plan=self.plan()
        self.assertEqual(plan.origin,"adjacent")
        self.assertEqual(plan.target.path,self.target)
        self.assertEqual(plan.target.size,7)
        self.assertEqual(plan.scope,"stable")
        self.assertEqual(before,{p:p.read_bytes() for p in before})
        self.assertFalse(self.rollback.exists())
        self.assertFalse(self.user.parent.exists())

    def test_same_bytes_no_op(self):
        self.target.write_bytes(b"backup!")
        result=self.assess()
        self.assertEqual(result.status,"unchanged")
        self.assertIsNone(result.plan)

    def test_size_mismatch_and_missing_target_block(self):
        self.target.write_bytes(b"short")
        self.assertIn("lengths differ",self.assess().detail)
        self.target.unlink()
        self.assertIn("No existing save",self.assess().detail)
        self.assertFalse(self.user.parent.exists())
        self.assertFalse(self.rollback.exists())

    def test_mismatch_rom_and_console_do_not_read_save_candidates(self):
        self.rom.write_bytes(b"DIFFERENT")
        with patch.object(recovery,"_paths",side_effect=AssertionError):
            self.assertIn("ROM bytes",self.assess().detail)
            other=self.root/"other.nes"
            other.write_bytes(b"NES")
            self.assertIn("different console",
                          restore.assess_restore(other,"nes",self.packet).detail)

    def test_corrupt_packet_blocks(self):
        raw=self.packet.read_bytes()
        self.packet.write_bytes(raw[:-1]+b"x")
        self.assertEqual(self.assess().status,"blocked")
        self.unchanged()

    def test_fallback_precedence_blocks_adjacent_packet(self):
        self.user.parent.mkdir()
        self.user.write_bytes(b"newer!!")
        result=self.assess()
        self.assertIn("active save location",result.detail)
        self.unchanged()

    def test_user_target_restore_leaves_adjacent_untouched(self):
        self.user.parent.mkdir()
        self.user.write_bytes(b"other!!")
        user_packet=self.root/"user.apsave"
        recovery.create_backup(self.rom,"gba","user",user_packet)
        self.user.write_bytes(b"latest!")
        plan=restore.assess_restore(self.rom,"gba",user_packet).plan
        self.assertEqual(plan.origin,"user")
        result=self.apply(plan)
        self.assertEqual(result.status,"published_verified")
        self.assertEqual(self.user.read_bytes(),b"other!!")
        self.unchanged()

    def test_private_scope_isolated_and_stable_packet_blocked(self):
        self.user.parent.mkdir()
        self.user.write_bytes(b"private")
        with patch.object(recovery,"private_candidate_scope",return_value="3.3.1-candidate"):
            self.assertIn("different build scope",self.assess().detail)
            private=self.root/"private.apsave"
            recovery.create_backup(self.rom,"gba","user",private)
            self.user.write_bytes(b"changed")
            plan=restore.assess_restore(self.rom,"gba",private).plan
            self.assertEqual(plan.scope,"3.3.1-candidate")
            self.assertEqual([entry[0] for entry in plan.candidates],["user"])
            self.assertEqual(self.apply(plan).status,"published_verified")
        self.assertEqual(self.user.read_bytes(),b"private")
        self.unchanged()

    def test_linked_candidate_blocks_even_if_fallback_is_available(self):
        actual=self.root/"actual.sav"
        actual.write_bytes(b"actual!")
        self.target.unlink()
        try:
            self.target.symlink_to(actual)
        except OSError as exc:
            self.skipTest(str(exc))
        self.user.parent.mkdir()
        self.user.write_bytes(b"newer!!")
        self.assertEqual(self.assess().status,"blocked")
        self.assertEqual(actual.read_bytes(),b"actual!")

    def test_rollback_and_atomic_restore_success(self):
        plan=self.plan()
        original_packet=self.packet.read_bytes()
        result=self.apply(plan)
        self.assertEqual(result.status,"published_verified")
        self.assertEqual(result.rollback,self.rollback)
        meta=recovery.verify_backup(self.rollback)
        self.assertEqual(meta["save_sha256"],plan.target.digest)
        self.assertEqual(self.rollback.read_bytes()[-7:],b"current")
        self.assertEqual(self.target.read_bytes(),b"backup!")
        self.assertEqual(self.packet.read_bytes(),original_packet)
        self.assertEqual(list(self.root.glob(".ap-restore-*.tmp")),[])

    def test_existing_rollback_is_never_overwritten(self):
        self.rollback.write_bytes(b"keep me")
        with self.assertRaises(FileExistsError):
            self.apply()
        self.assertEqual(self.rollback.read_bytes(),b"keep me")
        self.unchanged()

    def test_offline_guard_denial_never_creates_rollback(self):
        with self.assertRaises(ValueError):
            self.apply(ready=lambda:False)
        self.assertFalse(self.rollback.exists())
        self.unchanged()

    def test_guard_loss_after_rollback_retains_it_and_no_publish(self):
        plan=self.plan()
        ready=Mock(side_effect=[True,True,False])
        with self.assertRaises(ValueError):
            self.apply(plan,ready=ready)
        self.assertEqual(ready.call_count,3)
        self.assertEqual(recovery.verify_backup(self.rollback)["save_sha256"],plan.target.digest)
        self.unchanged()

    def test_same_size_target_change_invalidates_review(self):
        plan=self.plan()
        self.target.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.assertEqual(self.target.read_bytes(),b"changed")
        self.assertFalse(self.rollback.exists())

    def test_new_fallback_invalidates_review(self):
        plan=self.plan()
        self.user.parent.mkdir()
        self.user.write_bytes(b"newer!!")
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.assertFalse(self.rollback.exists())
        self.unchanged()

    def test_packet_replacement_invalidates_review(self):
        plan=self.plan()
        old=self.packet.read_bytes()
        self.packet.unlink()
        self.packet.write_bytes(old)
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.assertFalse(self.rollback.exists())
        self.unchanged()

    def test_rollback_write_failure_leaves_save_untouched(self):
        plan=self.plan()
        with patch.object(recovery.os,"fsync",side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.apply(plan)
        self.assertFalse(self.rollback.exists())
        self.unchanged()

    def test_staging_flush_failure_retains_verified_rollback(self):
        plan=self.plan()
        with patch.object(restore.os,"fsync",side_effect=[None] * (2 if restore.sys.platform == "linux" else 1) + [OSError("staging flush")]):
            with self.assertRaises(OSError):
                self.apply(plan)
        self.assertEqual(recovery.verify_backup(self.rollback)["save_sha256"],plan.target.digest)
        self.unchanged()

    def test_replace_failure_retains_rollback_and_cleans_temp(self):
        plan=self.plan()
        with patch.object(restore.os,"replace",side_effect=OSError("replace denied")):
            with self.assertRaises(OSError):
                self.apply(plan)
        self.assertEqual(recovery.verify_backup(self.rollback)["save_sha256"],plan.target.digest)
        self.unchanged()

    def test_rollback_changed_after_staging_prevents_publication(self):
        plan=self.plan()
        original=restore._recheck
        calls=0
        def recheck(p):
            nonlocal calls
            calls+=1
            if calls==2:
                self.rollback.write_bytes(b"corrupt")
            return original(p)
        with patch.object(restore,"_recheck",side_effect=recheck):
            with self.assertRaises(ValueError):
                self.apply(plan)
        self.unchanged()

    def test_target_changed_after_rollback_preserves_newer_save(self):
        plan=self.plan()
        original=restore._recheck
        calls=0
        def recheck(p):
            nonlocal calls
            calls+=1
            if calls==2:
                self.target.write_bytes(b"changed")
            return original(p)
        with patch.object(restore,"_recheck",side_effect=recheck):
            with self.assertRaises(ValueError):
                self.apply(plan)
        self.assertEqual(self.target.read_bytes(),b"changed")
        self.assertEqual(recovery.verify_backup(self.rollback)["save_sha256"],plan.target.digest)
        self.assertEqual(list(self.root.glob(".ap-restore-*.tmp")),[])

    def test_private_candidate_change_invalidates_review(self):
        self.user.parent.mkdir()
        self.user.write_bytes(b"private")
        packet=self.root/"private.apsave"
        with patch.object(recovery,"private_candidate_scope",return_value="3.3.1-candidate"):
            recovery.create_backup(self.rom,"gba","user",packet)
            self.user.write_bytes(b"changed")
            plan=restore.assess_restore(self.rom,"gba",packet).plan
        with patch.object(recovery,"private_candidate_scope",return_value="3.3-candidate"):
            with self.assertRaises(ValueError):
                self.apply(plan)
        self.assertEqual(self.user.read_bytes(),b"changed")
        self.assertFalse(self.rollback.exists())

    def test_post_publish_readback_failure_reports_uncertainty_not_rollback(self):
        plan=self.plan()
        snapshot=restore._snapshot
        replace=restore.os.replace
        published=False
        def wrapped_replace(source,destination):
            nonlocal published
            replace(source,destination)
            published=True
        def wrapped_snapshot(path,limit):
            if published and Path(path)==self.target:
                raise OSError("post-publication read failed")
            return snapshot(path,limit)
        with patch.object(restore.os,"replace",side_effect=wrapped_replace), \
                patch.object(restore,"_snapshot",side_effect=wrapped_snapshot):
            result=self.apply(plan)
        self.assertEqual(result.status,"published_unverified")
        self.assertEqual(self.target.read_bytes(),b"backup!")
        self.assertEqual(recovery.verify_backup(self.rollback)["save_sha256"],plan.target.digest)
