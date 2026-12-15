"""Replay cursor, coverage and real Tk lifecycle tests."""
import os
from types import SimpleNamespace
import unittest

from anything_plays.trajectory_replay import ReplayCursor, action_coverage, ActionCoverage


def observation(raw, confirmed):
    return SimpleNamespace(raw=raw, confirmed=confirmed, suppressed=0)


def result():
    idle = observation(((), ()), ((), ()))
    a = observation((("A",), ("B",)), (("A",), ()))
    b = observation((("A",), ("B",)), ((), ("B",)))
    return SimpleNamespace(rows=(
        SimpleNamespace(phase="Idle", positions=(None, None), left=idle, right=idle),
        SimpleNamespace(phase="Hold", positions=((.25,.5), (.75,.5)), left=a, right=b),
        SimpleNamespace(phase="Hold", positions=((.5,.5), (.75,.5)), left=a, right=b),
        SimpleNamespace(phase="Release", positions=(None,None), left=idle, right=idle),
    ))


class ReplayTests(unittest.TestCase):
    def test_coverage_is_per_layout_and_player(self):
        self.assertEqual(action_coverage(result()), (
            (ActionCoverage("A", 2, 2),), (ActionCoverage("B", 2, 0),),
            (ActionCoverage("A", 2, 0),), (ActionCoverage("B", 2, 2),),
        ))

    def test_cursor_clamps_and_never_wraps(self):
        cursor = ReplayCursor(result())
        self.assertEqual(cursor.current.phase, "Idle")
        cursor.seek(-10)
        self.assertEqual(cursor.index, 0)
        cursor.advance()
        self.assertEqual(cursor.index, 1)
        cursor.seek(100)
        self.assertTrue(cursor.finished)
        cursor.advance()
        self.assertEqual(cursor.current.phase, "Release")

    def test_invalid_cursor_indices_and_sizes(self):
        cursor = ReplayCursor(result())
        for value in (True, 1.5, "2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                cursor.seek(value)
        for rows in ((), (None,) * 65):
            with self.assertRaises(ValueError):
                ReplayCursor(SimpleNamespace(rows=rows))

    def test_single_observation_is_finished(self):
        cursor = ReplayCursor(SimpleNamespace(rows=result().rows[:1]))
        self.assertTrue(cursor.finished)
        cursor.advance()
        self.assertEqual(cursor.index, 0)


class ReplayTkTests(unittest.TestCase):
    def test_real_playback_steps_and_parent_destroy_cancel_pending_timer(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_trajectory_replay import show_trajectory_replay
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        parent = tk.Toplevel(root)
        snapshot = result()
        win = show_trajectory_replay(parent, snapshot)
        self.assertIs(show_trajectory_replay(parent, snapshot), win)
        root.update()

        def descendants(w):
            for child in w.winfo_children():
                yield child
                yield from descendants(child)

        widgets = list(descendants(win))
        buttons = {w.cget("text"): w for w in widgets if isinstance(w, ttk.Button)}
        table = next(w for w in widgets if isinstance(w, ttk.Treeview))
        self.assertEqual(len(table.get_children()), 4)
        board = next(w for w in widgets if isinstance(w, tk.Canvas))
        buttons["Next"].invoke()
        self.assertEqual(len(board.find_withtag("all")), 8)
        buttons["Restart"].invoke()
        self.assertEqual(len(board.find_withtag("all")), 4)
        buttons["Play"].invoke()
        self.assertEqual(buttons["Play"].cget("text"), "Pause")
        # Tk event loop advances the timer, not a mocked cursor.
        done = tk.BooleanVar(root)
        root.after(350, lambda: done.set(True))
        root.wait_variable(done)
        self.assertGreater(len(board.find_withtag("all")), 4)
        buttons["Play"].invoke()
        self.assertEqual(buttons["Play"].cget("text"), "Play")
        buttons["Play"].invoke()
        parent.destroy()
        self.assertIsNone(parent._trajectory_replay)
        done.set(False)
        root.after(350, lambda: done.set(True))
        root.wait_variable(done)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
