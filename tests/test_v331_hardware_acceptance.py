"""Explicit human evidence, no false passes, private strings or raw paths."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from anything_plays.hardware_acceptance import (
    CHECKS, PLATFORMS, STATUSES, empty_results, build_report,
)


class HardwareReportTests(unittest.TestCase):
    def test_fresh_report_is_fully_untested(self):
        results = empty_results()
        report = build_report(PLATFORMS[-1], results)
        self.assertEqual(len(results), len(CHECKS))
        self.assertEqual(report["totals"]["pass"], 0)
        self.assertEqual(report["totals"]["not_tested"], len(CHECKS))
        self.assertIs(report["release_signed_off"], False)
        self.assertEqual(
            [item["id"] for item in report["checks"]],
            [row[0] for row in CHECKS],
        )

    def test_explicit_results_have_distinct_totals(self):
        results = empty_results()
        results["installation"] = "pass"
        results["camera_permission"] = "fail"
        results["bluetooth_controller"] = "not_applicable"
        report = build_report("Linux x64", results)
        self.assertEqual(report["totals"]["pass"], 1)
        self.assertEqual(report["totals"]["fail"], 1)
        self.assertEqual(report["totals"]["not_applicable"], 1)
        self.assertEqual(report["totals"]["not_tested"], len(CHECKS)-3)
        self.assertFalse(report["release_signed_off"])

    def test_all_reported_passes_are_still_not_automatic_certification(self):
        report = build_report("Windows x64", {
            key: "pass" for key in empty_results()
        })
        self.assertEqual(report["totals"]["pass"], len(CHECKS))
        self.assertIs(report["release_signed_off"], False)
        self.assertIn("one host", report["limitations"])

    def test_rejects_extra_and_missing_keys(self):
        for bad in ({"not_a_field": "pass"}, {}, {**empty_results(),
                     "device_serial": "private"}, {"camera_permission": "pass"}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    build_report("Windows x64", bad)

    def test_rejects_untrusted_values_and_platform(self):
        for value in ("pass /Users/alice/video.mp4", True, 1, None, {}, "PASS"):
            with self.subTest(value=value):
                results = empty_results()
                results["installation"] = value
                with self.assertRaises(ValueError):
                    build_report("Windows x64", results)
        with self.assertRaises(ValueError):
            build_report("Windows x64 /Users/private", empty_results())
        with self.assertRaises(ValueError):
            build_report(True, empty_results())
        with self.assertRaises(ValueError):
            build_report("Windows x64", list(empty_results().values()))

    def test_serialization_contains_only_bounded_allowlist(self):
        results = empty_results()
        results["obs_capture"] = "pass"
        report = json.loads(json.dumps(build_report("macOS Apple Silicon", results)))
        self.assertEqual(set(report), {
            "format", "version", "scope", "platform", "checks",
            "totals", "release_signed_off", "limitations"
        })
        self.assertEqual(set(report["totals"]), set(STATUSES))
        self.assertEqual(
            {tuple(item) for item in report["checks"]},
            {("id", "result")},
        )


class HardwareDialogTests(unittest.TestCase):
    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
            self.root.withdraw()
        except Exception:
            self.skipTest("Real Tk display unavailable on this host.")

    def tearDown(self):
        if hasattr(self, "root"):
            self.root.destroy()

    @staticmethod
    def descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from HardwareDialogTests.descendants(child)

    def test_real_window_copy_reset_and_close(self):
        from tkinter import ttk
        from anything_plays.ui_hardware_acceptance import show_hardware_acceptance
        app = SimpleNamespace(root=self.root)
        window = show_hardware_acceptance(app)
        self.assertIs(show_hardware_acceptance(app), window)
        self.root.update_idletasks()
        combos = [
            w for w in self.descendants(window)
            if isinstance(w, ttk.Combobox)
        ]
        self.assertEqual(len(combos), len(CHECKS) + 1)
        self.assertEqual(len([w for w in combos if w.get() == "Not tested"]),
                         len(CHECKS))
        buttons = {
            w.cget("text"): w
            for w in self.descendants(window) if isinstance(w, ttk.Button)
        }
        buttons["Copy safe hardware report"].invoke()
        report = json.loads(self.root.clipboard_get())
        self.assertEqual(report["totals"]["pass"], 0)
        combos[1].set("Pass — I observed this")
        buttons["Copy safe hardware report"].invoke()
        report = json.loads(self.root.clipboard_get())
        self.assertEqual(report["totals"]["pass"], 1)
        buttons["Reset all"].invoke()
        self.assertEqual(combos[1].get(), "Not tested")
        buttons["Close"].invoke()
        self.assertIsNone(app._hardware_acceptance_window)
