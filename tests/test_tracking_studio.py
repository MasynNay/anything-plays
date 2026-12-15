"""Tracking Studio navigation, read-only status and real Tk controls."""
from types import SimpleNamespace
import unittest
import os
from unittest.mock import Mock, patch
import tkinter as tk
from tkinter import ttk

from anything_plays.ui_tracking_studio import TOOLS, launch_tool, show_tracking_studio, studio_summary


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(system_key=SimpleNamespace(get=lambda: "gba"),
                                   armed=False, _closing=False,
                                   open_calibration_wizard=Mock())
        self.model = SimpleNamespace(secondary_enabled=True, frames=3)

    def test_summary_reads_visible_model_without_mutation(self):
        with patch("anything_plays.ui_tracking_studio.snapshot_playground",
                   return_value=self.model) as snapshot:
            summary = studio_summary(self.app)
        snapshot.assert_called_once_with(self.app)
        self.assertIn("Secondary object enabled", summary)
        self.assertIn("3 confirmation", summary)
        self.assertIn("Controls paused", summary)
        self.app.open_calibration_wizard.assert_not_called()

    def test_calibration_is_explicit(self):
        launch_tool(self.app, None, "calibration")
        self.app.open_calibration_wizard.assert_called_once_with()

    def test_synthetic_tools_receive_fresh_snapshots(self):
        parent = object()
        with patch("anything_plays.ui_tracking_studio.snapshot_playground",
                   return_value=self.model) as snapshot, \
                patch("anything_plays.ui_layout_audit.show_layout_audit") as layout, \
                patch("anything_plays.ui_scenario_lab.show_scenario_lab") as scenario:
            launch_tool(self.app, parent, "layout")
            launch_tool(self.app, parent, "scenario")
        self.assertEqual(snapshot.call_count, 2)
        layout.assert_called_once_with(parent, self.model)
        scenario.assert_called_once_with(parent, self.model)

    def test_live_and_playground_delegate(self):
        with patch("anything_plays.ui_live_tracking_inspector.show_live_tracking_inspector") as live, \
                patch("anything_plays.ui_control_playground.show_control_playground") as playground:
            launch_tool(self.app, None, "live")
            launch_tool(self.app, None, "playground")
        live.assert_called_once_with(self.app)
        playground.assert_called_once_with(self.app)

    def test_no_tools_open_during_shutdown(self):
        self.app._closing = True
        for key, _, _ in TOOLS:
            self.assertIsNone(launch_tool(self.app, None, key))
        self.app.open_calibration_wizard.assert_not_called()

    def test_unknown_tool_rejected(self):
        with self.assertRaises(ValueError):
            launch_tool(self.app, None, "invalid")

    def test_real_window_routes_buttons_and_preserves_single_instance(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(f"Tk display unavailable: {exc}")
        self.addCleanup(root.destroy)
        root.withdraw()
        self.app.root = root
        with patch("anything_plays.ui_tracking_studio.studio_summary", return_value="Current setup") as summary, \
                patch("anything_plays.ui_tracking_studio.launch_tool") as launch:
            win = show_tracking_studio(self.app)
            self.assertIs(show_tracking_studio(self.app), win)
            launch.assert_not_called()
            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)
            buttons = [w for w in descendants(win) if isinstance(w, ttk.Button)]
            opens = [b for b in buttons if b.cget("text") == "Open"]
            self.assertEqual(len(opens), len(TOOLS))
            for button in opens:
                button.invoke()
            self.assertEqual([call.args[2] for call in launch.call_args_list],
                             [key for key, _, _ in TOOLS])
            next(b for b in buttons if b.cget("text") == "Refresh status").invoke()
            self.assertEqual(summary.call_count, 2)
            next(b for b in buttons if b.cget("text") == "Close").invoke()
            self.assertIsNone(self.app._tracking_studio_window)


if __name__ == "__main__":
    unittest.main()
