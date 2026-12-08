"""Bound blocked filesystem scan workers and retire stale results."""
from pathlib import Path
from unittest.mock import patch
import unittest

from anything_plays.ui_library import MAX_ROM_SCAN_POLLS, MAX_ROM_SCAN_WORKERS
from test_v331_rom_shelf_fault_recovery import ShelfHost


class ParkedWorker:
    pending = []
    def __init__(self, *, target, daemon, name):
        self.target=target
    def start(self):
        self.pending.append(self.target)


class ScanWorkerBoundsTests(unittest.TestCase):
    def setUp(self):
        ParkedWorker.pending=[]
        self.app=ShelfHost("synthetic")
        self.thread=patch("anything_plays.ui_library.Thread",ParkedWorker)
        self.thread.start()
        self.addCleanup(self.thread.stop)

    def test_repeated_refreshes_never_create_unbounded_workers(self):
        for _ in range(20):
            self.app.populate_inline_library()
        self.assertEqual(len(ParkedWorker.pending),MAX_ROM_SCAN_WORKERS)
        self.assertIn("still waiting",self.app.library_summary.get())
        self.assertEqual(self.app.root.after.call_count,MAX_ROM_SCAN_WORKERS)

    def test_worker_completion_restores_capacity(self):
        self.app.populate_inline_library()
        self.app.populate_inline_library()
        with patch("anything_plays.ui_library.scan_rom_directory",return_value=[]):
            ParkedWorker.pending.pop(0)()
        self.app.populate_inline_library()
        self.assertEqual(len(ParkedWorker.pending),MAX_ROM_SCAN_WORKERS)
        self.assertIn("Scanning",self.app.library_summary.get())

    def test_timeout_cancels_ownership_and_rejects_late_result(self):
        self.app.populate_inline_library()
        generation=self.app._rom_scan_generation
        first=self.app.root.after.call_args.args[1]
        from queue import Queue
        queue=Queue()
        self.app._poll_rom_scan(generation,queue,MAX_ROM_SCAN_POLLS)
        self.assertTrue(self.app._rom_scan_cancel.is_set())
        self.assertFalse(self.app._rom_results_ready)
        self.assertIn("stopped waiting",self.app.library_summary.get())
        with patch("anything_plays.ui_library.scan_rom_directory",
                   return_value=[Path("late.gba")]):
            ParkedWorker.pending.pop(0)()
        first()
        self.app._render_rom_batch.assert_not_called()

    def test_scheduler_failure_revokes_scan(self):
        self.app.root.after.side_effect=RuntimeError("private native path")
        self.app.populate_inline_library()
        self.assertTrue(self.app._rom_scan_cancel.is_set())
        self.assertIn("interrupted",self.app.library_summary.get())
        self.assertNotIn("private",self.app.library_summary.get())

    def test_thread_creation_failure_does_not_consume_capacity(self):
        with patch("anything_plays.ui_library.Thread",side_effect=RuntimeError("private")):
            self.app.populate_inline_library()
        self.assertIn("Could not start",self.app.library_summary.get())
        self.assertTrue(self.app._rom_scan_workers[0].is_set())
        self.app.populate_inline_library()
        self.assertEqual(len(ParkedWorker.pending),1)

    def test_rejected_old_poll_does_not_cancel_new_scan(self):
        self.app.populate_inline_library()
        old=self.app._rom_scan_generation
        self.app.populate_inline_library()
        new=self.app._rom_scan_cancel
        self.app._expire_rom_scan(old)
        self.assertFalse(new.is_set())
        self.assertIn("Scanning",self.app.library_summary.get())


if __name__=="__main__":
    unittest.main()
