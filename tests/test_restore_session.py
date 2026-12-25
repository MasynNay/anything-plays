"""Application transitions, application-owned worker and real recovery bytes."""
import ctypes as C
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from anything_plays.libretro_save import SaveRAM
from anything_plays.restore_session import RestoreGate, lifecycle_action
from anything_plays.restore_review import assess_review, prepare_review, prepare_undo, commit_review, run_reserved
from anything_plays.save_recovery import create_backup, verify_backup
from anything_plays import save_restore


def idle_app():
    return NS(_restore_gate=RestoreGate(), _closing=False, game_status=Mock(),
              emu=NS(thread=None, running=False, launching=False),
              external_process=None, current_rom=None, _core_install_busy=False)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.app = idle_app()
        self.gate = self.app._restore_gate

    def claim(self):
        return self.gate.acquire(self.app, self.gate.epoch)

    def test_block_launch_native_teardown_and_unknown_worker(self):
        for key, value in (("launching", True), ("running", True),
                           ("thread", NS(is_alive=lambda: True)), ("thread", object()),
                           ("thread", NS(is_alive=Mock(side_effect=OSError)))):
            with self.subTest(key=key), patch.object(self.app.emu, key, value):
                self.assertIsNone(self.claim())
        self.assertFalse(self.gate.active)

    def test_block_close_update_loaded_rom_and_external_process(self):
        for key, value in (("_closing", True), ("_core_install_busy", True),
                           ("current_rom", "game.gb"), ("external_process", NS(poll=lambda: None)),
                           ("external_process", NS(poll=Mock(side_effect=OSError)))):
            with self.subTest(key=key), patch.object(self.app, key, value):
                self.assertIsNone(self.claim())

    def test_detached_process_remains_a_blocker_until_confirmed_exit(self):
        process = NS(poll=Mock(return_value=None))
        self.gate.retiring(process)
        self.assertIsNone(self.claim())
        process.poll.side_effect = RuntimeError
        self.assertIsNone(self.claim())
        process.poll.side_effect = None
        process.poll.return_value = 0
        self.assertTrue(self.claim().ready())

    def test_exclusive_lease_and_stale_release(self):
        first = self.claim()
        self.assertIsNone(self.claim())
        self.assertFalse(self.gate.begin_transition())
        first.release()
        second = self.claim()
        first.release()
        self.assertFalse(first.ready())
        self.assertTrue(second.ready())
        self.app._closing = True
        self.assertFalse(second.ready())
        second.release()
        self.assertFalse(self.gate.active)

    def test_nested_callbacks_and_exception_invalidate_old_review(self):
        epoch = self.gate.epoch
        @lifecycle_action
        def inner(app):
            self.assertIsNone(self.claim())
            raise RuntimeError("transition failed")
        @lifecycle_action
        def outer(app):
            self.assertIsNone(self.claim())
            inner(app)
        with self.assertRaises(RuntimeError):
            outer(self.app)
        self.assertIsNone(self.gate.acquire(self.app, epoch))
        self.assertIsNotNone(self.claim())

    def test_racing_claims_only_one_wins(self):
        barrier = threading.Barrier(6)
        won = []
        epoch = self.gate.epoch
        def compete():
            barrier.wait(5)
            lease = self.gate.acquire(self.app, epoch)
            if lease:
                won.append(lease)
        threads = [threading.Thread(target=compete) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(6)
        self.assertEqual(len(won), 1)
        won[0].release()

    def test_application_callbacks_are_guarded_before_side_effects(self):
        from app import App
        app = self.app
        lease = self.claim()
        app.system_key = Mock()
        app._active_profile_system = "gb"
        app.external_fallback_enabled = True
        app.n64_embedded = Mock()
        app.n64_embedded.get.return_value = False
        for name, args in (("close", ()), ("unload_rom", ()), ("retry_current_rom", ()),
                           ("start_rom", ("game.gb",)), ("load_rom", ()),
                           ("start_external_rom", ("game.gb",)), ("stop_external_emulator", ()),
                           ("install_emulator_updates", ()), ("restore_bundled_emulator", ()),
                           ("switch_system", ()), ("_switch_3d_backend", ("n64",)),
                           ("set_rom_directory", ()), ("clear_rom_directory", ()),
                           ("populate_inline_library", ())):
            with self.subTest(name=name):
                self.assertIs(getattr(App, name)(app, *args), False)
        app.system_key.set.assert_called_once_with("gb")
        app.n64_embedded.set.assert_called_once_with(True)
        self.assertTrue(lease.ready())
        self.assertFalse(app._closing)

    def test_actual_external_teardown_keeps_unconfirmed_handle(self):
        from anything_plays.ui_external import ExternalBackendMixin
        process = NS(poll=Mock(return_value=None), terminate=Mock())
        self.app.external_process = process
        ExternalBackendMixin.stop_external_emulator(self.app)
        self.assertIsNone(self.app.external_process)
        self.assertIsNone(self.claim())
        process.poll.return_value = 0
        self.assertIsNotNone(self.claim())


class Fixture:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.rom = self.folder / "sample.gb"
        rom = bytearray(32768)
        rom[0x147] = 3
        rom[0x149] = 2
        rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 255
        self.rom.write_bytes(rom)
        self.save = self.rom.with_suffix(".sav")
        self.packet = self.folder / "prior.apsave"
        self.incoming = b"B" * 8192
        self.current = b"C" * 8192
        self.save.write_bytes(self.incoming)
        env = patch.dict(os.environ, {"XDG_DATA_HOME": str(self.folder / "data")})
        env.start()
        self.addCleanup(env.stop)
        create_backup(self.rom, "gb", "adjacent", self.packet)
        self.save.write_bytes(self.current)
        self.app = idle_app()
        self.gate = self.app._restore_gate

    def review(self):
        return prepare_review(self.rom, "gb", self.packet)

    def apply(self, review):
        return commit_review(review, self.gate.acquire(self.app, self.gate.epoch))


@unittest.skipUnless(sys.platform == "linux", "Linux restore rollout")
class ReviewTests(Fixture, unittest.TestCase):
    def test_restore_read_native_buffer_then_undo(self):
        review = self.review()
        self.assertFalse(review.rollback.exists())
        self.assertEqual(self.apply(review).status, "published_verified")
        self.assertFalse(self.gate.active)
        self.assertEqual(verify_backup(review.rollback)["save_sha256"], review.plan.target.digest)
        self.assertEqual(review.rollback.stat().st_mode & 0o077, 0)
        memory = C.create_string_buffer(8192)
        SaveRAM(self.rom, lambda _: C.addressof(memory), lambda _: 8192).restore()
        self.assertEqual(memory.raw, self.incoming)
        undo = prepare_review(self.rom, "gb", review.rollback)
        self.assertEqual(self.apply(undo).status, "published_verified")
        self.assertEqual(self.save.read_bytes(), self.current)
        self.assertTrue(undo.rollback.is_file())
        self.assertNotEqual(undo.rollback, review.rollback)

    def test_second_reservation_cannot_overwrite_a_locked_directory(self):
        import fcntl
        review = self.review()
        fd = os.open(self.folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                self.apply(review)
            self.assertFalse(review.rollback.exists())
            self.assertFalse(self.gate.active)
            self.assertEqual(self.save.read_bytes(), self.current)
        finally:
            os.close(fd)
        self.assertEqual(self.apply(review).status, "published_verified")

    def test_readiness_agrees_with_actual_platform_and_permissions(self):
        self.assertEqual(assess_review(self.rom, "gb", self.packet).status, "eligible")
        self.save.chmod(0o400)
        result = assess_review(self.rom, "gb", self.packet)
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.plan)
        self.assertIn("permissions", result.detail)

    def test_read_only_target_is_never_replaced(self):
        self.save.chmod(0o400)
        with self.assertRaises(ValueError):
            self.review()
        self.assertEqual(self.save.read_bytes(), self.current)

    def test_invalid_header_and_other_platform_rejected(self):
        with patch("anything_plays.restore_review.sys.platform", "darwin"):
            with self.assertRaises(ValueError):
                self.review()
        rom = bytearray(self.rom.read_bytes())
        rom[0x14D] ^= 1
        self.rom.write_bytes(rom)
        self.packet.unlink()
        self.save.write_bytes(self.incoming)
        create_backup(self.rom, "gb", "adjacent", self.packet)
        self.save.write_bytes(self.current)
        with self.assertRaisesRegex(ValueError, "MBC1"):
            self.review()

    def test_cartridge_header_and_save_size_must_agree(self):
        for cartridge, ram_code in ((0x10, 2), (0x1E, 2), (0x03, 3), (0x13, 0), (0x1B, 4)):
            with self.subTest(cartridge=cartridge, ram_code=ram_code):
                data = bytearray(self.rom.read_bytes())
                data[0x147], data[0x149] = cartridge, ram_code
                data[0x14D] = (-sum(data[0x134:0x14D]) - 25) & 255
                self.rom.write_bytes(data)
                self.save.write_bytes(self.incoming)
                self.packet.unlink()
                create_backup(self.rom, "gb", "adjacent", self.packet)
                self.save.write_bytes(self.current)
                with self.assertRaisesRegex(ValueError, "MBC1"):
                    self.review()
                self.assertEqual(self.save.read_bytes(), self.current)
        self.assertFalse(list(self.folder.glob("rollback-*")))

    def test_occupied_rollback_path_is_preserved(self):
        review = self.review()
        review.rollback.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.apply(review)
        self.assertEqual(review.rollback.read_bytes(), b"keep")
        self.assertFalse(self.gate.active)
        self.assertEqual(self.save.read_bytes(), self.current)

    def test_rollback_directory_sync_failure_aborts_before_replace(self):
        review = self.review()
        with patch.object(save_restore, "_sync_directory", side_effect=OSError):
            with self.assertRaises(OSError):
                self.apply(review)
        self.assertFalse(self.gate.active)
        self.assertEqual(self.save.read_bytes(), self.current)
        verify_backup(review.rollback)

    def test_target_directory_sync_failure_is_uncertain(self):
        review = self.review()
        with patch.object(save_restore, "_sync_directory", side_effect=[None, OSError]):
            result = self.apply(review)
        self.assertEqual(result.status, "published_unverified")
        self.assertEqual(self.save.read_bytes(), self.incoming)
        self.assertFalse(self.gate.active)
        verify_backup(review.rollback)

    def test_new_save_after_confirmation_requires_new_review(self):
        review = self.review()
        self.save.write_bytes(b"D" * 8192)
        with self.assertRaises(ValueError):
            self.apply(review)
        self.assertEqual(self.save.read_bytes(), b"D" * 8192)
        self.assertFalse(self.gate.active)
        self.assertFalse(review.rollback.exists())

    def test_undo_rejects_progress_saved_since_restoration(self):
        previous = self.review()
        self.apply(previous)
        self.save.write_bytes(b"N" * 8192)
        with self.assertRaisesRegex(ValueError, "rollback changed"):
            prepare_undo(previous)
        self.assertEqual(self.save.read_bytes(), b"N" * 8192)

    def test_undo_rejects_substituted_valid_packet(self):
        previous = self.review()
        self.apply(previous)
        previous.rollback.unlink()
        self.save.write_bytes(b"N" * 8192)
        create_backup(self.rom, "gb", "adjacent", previous.rollback)
        self.save.write_bytes(self.incoming)
        with self.assertRaisesRegex(ValueError, "rollback changed"):
            prepare_undo(previous)

    def test_storage_errors_are_actionable_and_do_not_echo_exception_paths(self):
        import errno
        from anything_plays.ui_restore_review import _failure_summary
        for error, expected in ((BlockingIOError("secret"), "busy"),
                                (FileExistsError("secret"), "already in use"),
                                (PermissionError("secret"), "Access denied"),
                                (OSError(errno.ENOSPC, "secret"), "full"),
                                (ValueError("secret"), "changed"),
                                (RuntimeError("secret"), "Verify")):
            with self.subTest(error=type(error).__name__):
                summary = _failure_summary(error)
                self.assertIn(expected, summary)
                self.assertNotIn("secret", summary)

    def test_start_failure_releases_lease(self):
        from anything_plays import ui_restore_review as ui
        with patch.object(ui, "Thread", side_effect=RuntimeError):
            self.assertFalse(ui.start_restore(self.app, self.review(), self.gate.epoch, Mock()))
        self.assertFalse(self.gate.active)
        self.assertEqual(self.save.read_bytes(), self.current)


@unittest.skipUnless(sys.platform == "linux", "Linux restore rollout")
class TkRestoreTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        import tkinter as tk
        from tkinter import ttk
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        self.root = self.app.root = root
        self.app.system_key = tk.StringVar(root, value="gb")
        self.addCleanup(delattr, self.app, "system_key")
        self.errors = errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        self.ttk = ttk
        root.update()

    def widgets(self, parent):
        for item in parent.winfo_children():
            yield item
            yield from self.widgets(item)

    def buttons(self, parent):
        return {w.cget("text"): w for w in self.widgets(parent)
                if isinstance(w, self.ttk.Button)}

    def wait_for(self, predicate):
        import time
        until = time.monotonic() + 5
        while not predicate() and time.monotonic() < until:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.errors, self.errors)
        self.assertTrue(predicate())

    def test_real_review_defaults_to_cancel_and_requires_both_checks(self):
        from anything_plays.ui_restore_review import confirm_restore
        review = self.review()
        snapshots = []
        def respond(accept):
            buttons = self.buttons(self.root)
            action = buttons["Replace save"]
            boxes = [w for w in self.widgets(self.root) if isinstance(w, self.ttk.Checkbutton)]
            snapshots.append(action.instate(["disabled"]))
            boxes[0].invoke()
            snapshots.append(action.instate(["disabled"]))
            boxes[1].invoke()
            snapshots.append(action.instate(["!disabled"]))
            (action if accept else buttons["Cancel"]).invoke()
        for answer in (False, True):
            self.root.after(100, respond, answer)
            timeout = self.root.after(3000, lambda: [w.destroy() for w in self.root.winfo_children()])
            try:
                self.assertIs(confirm_restore(self.root, review), answer)
            finally:
                self.root.after_cancel(timeout)
        self.assertEqual(snapshots, [True] * 6)
        self.assertFalse(self.errors)
        self.assertEqual(self.save.read_bytes(), self.current)

    def open_catalog(self):
        from anything_plays import ui_save_recovery_catalog as ui
        win = ui.show_save_catalog(self.root, "gb", self.rom, ready=lambda: True, app=self.app)
        table = next(w for w in self.widgets(win) if isinstance(w, self.ttk.Treeview))
        buttons = self.buttons(win)
        with patch.object(ui.filedialog, "askdirectory", return_value=str(self.folder)):
            buttons["Choose folder…"].invoke()
        self.wait_for(lambda: len(table.get_children()) == 1)
        table.selection_set(table.get_children()[0])
        return win, buttons["Review and restore…"]

    def test_closed_catalog_releases_status_variable_immediately(self):
        import tkinter as tk
        win, _ = self.open_catalog()
        label = next(w for w in self.widgets(win) if isinstance(w, self.ttk.Label)
                     and w.cget("textvariable"))
        name = str(label.cget("textvariable"))
        self.assertTrue(self.root.tk.call("info", "exists", name))
        win.destroy()
        self.assertIsNone(self.root._backup_catalog)
        self.assertFalse(self.root.tk.call("info", "exists", name))
        self.assertFalse(self.errors)

    def test_stale_confirmation_after_lifecycle_change_is_discarded(self):
        from anything_plays import ui_save_recovery_catalog as ui
        win, button = self.open_catalog()
        def changed(*args):
            self.gate.begin_transition()
            self.gate.end_transition()
            return True
        with patch.object(ui, "confirm_restore", side_effect=changed) as confirm, \
                patch.object(ui, "start_restore") as start:
            button.invoke()
            self.wait_for(lambda: confirm.called and button.instate(["!disabled"]))
            start.assert_not_called()
        self.assertEqual(self.save.read_bytes(), self.current)
        self.assertEqual(list(self.folder.glob("rollback-*")), [])

    def test_verified_undo_uses_separate_review_and_retains_both_packets(self):
        from anything_plays import ui_save_recovery_catalog as ui
        from anything_plays import ui_restore_review as runner
        win, button = self.open_catalog()
        undo = self.buttons(win)["Review undo…"]
        self.assertTrue(undo.instate(["disabled"]))
        held = []
        def notified(*args, **kwargs):
            held.append(self.gate.active)
        with patch.object(ui, "confirm_restore", side_effect=[True, False, True]) as confirm, \
                patch.object(runner.messagebox, "showinfo", side_effect=notified), \
                patch.object(runner.messagebox, "showwarning") as warning:
            button.invoke()
            self.wait_for(lambda: len(held) == 1)
            self.assertEqual(self.save.read_bytes(), self.incoming)
            self.assertTrue(undo.instate(["!disabled"]))
            undo.invoke()
            self.wait_for(lambda: confirm.call_count == 2 and undo.instate(["!disabled"]))
            self.assertEqual(self.save.read_bytes(), self.incoming)
            self.assertEqual(len(list(self.folder.glob("rollback-*"))), 1)
            undo.invoke()
            self.wait_for(lambda: len(held) == 2)
            self.assertEqual(self.save.read_bytes(), self.current)
            self.assertEqual(len(list(self.folder.glob("rollback-*"))), 2)
            self.assertEqual(held, [True, True])
            self.assertFalse(self.gate.active)
            warning.assert_not_called()

    def test_close_catalog_during_worker_keeps_lease_and_root_notification(self):
        from anything_plays import ui_save_recovery_catalog as ui
        from anything_plays import ui_restore_review as runner
        began, release = threading.Event(), threading.Event()
        win, button = self.open_catalog()
        def paused(review, lease):
            began.set()
            if not release.wait(5):
                raise RuntimeError("timeout")
            return run_reserved(review, lease)
        with patch.object(ui, "confirm_restore", return_value=True), \
                patch.object(runner, "run_reserved", side_effect=paused), \
                patch.object(runner.messagebox, "showinfo") as notify, \
                patch.object(runner.messagebox, "showwarning") as warning:
            button.invoke()
            try:
                self.wait_for(began.is_set)
                win.destroy()
                self.assertTrue(self.gate.active)
                self.assertFalse(self.gate.begin_transition())
            finally:
                release.set()
            self.wait_for(lambda: notify.called or warning.called)
            warning.assert_not_called()
            self.assertFalse(self.gate.active)
            self.assertEqual(self.save.read_bytes(), self.incoming)
            self.assertEqual(len(list(self.folder.glob("rollback-*"))), 1)
