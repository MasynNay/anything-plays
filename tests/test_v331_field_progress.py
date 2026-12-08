"""Bounded, local-only manual QA progress: validation, safe writes and Tk UI."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from anything_plays.hardware_acceptance import CHECKS, empty_results
from anything_plays.hardware_acceptance_progress import (
    LocalAcceptanceProgress, MAX_PROGRESS_BYTES, FORMAT, VERSION,
)


class ProgressStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "physical_acceptance_progress.json"
        self.store = LocalAcceptanceProgress(self.path)

    def test_absent_is_unobserved_and_never_created_by_read(self):
        self.assertIsNone(self.store.load())
        self.assertFalse(self.path.exists())

    def test_exact_roundtrip_and_explicit_deletion(self):
        results = empty_results()
        results["camera_permission"] = "pass"
        results["gamecube_video_audio"] = "fail"
        self.store.save("Linux x64", results)
        self.assertEqual(self.store.load(), ("Linux x64", results))
        raw = self.path.read_text(encoding="utf-8")
        self.assertLessEqual(len(raw.encode("utf-8")), MAX_PROGRESS_BYTES)
        self.assertEqual(set(json.loads(raw)), {
            "format", "version", "platform", "results",
        })
        self.assertNotIn("release_signed_off", raw)
        self.assertNotIn("camera", raw.split('"results"', 1)[0])
        self.store.delete()
        self.assertIsNone(self.store.load())
        self.store.delete()

    def test_corrupt_duplicate_oversize_and_injected_fields_fail_closed(self):
        data = {"format": FORMAT, "version": VERSION,
                "platform": "Windows x64", "results": empty_results()}
        variants = (
            "{",
            "x" * (MAX_PROGRESS_BYTES + 1),
            json.dumps({**data, "device_id": "private"}),
            json.dumps({**data, "version": True}),
            json.dumps({**data, "results": {"camera_permission": "pass"}}),
            json.dumps({**data, "results": dict(empty_results(), installation="/private")}),
            '{"format":"x","format":"x"}',
            json.dumps({**data, "platform": "Windows x64 /home/private"}),
        )
        for invalid in variants:
            with self.subTest(sample=invalid[:40]):
                self.path.write_text(invalid, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.store.load()
                self.assertEqual(self.path.read_text(encoding="utf-8"), invalid)

    def test_invalid_save_preserves_existing_complete_document(self):
        clean = empty_results()
        self.store.save("macOS Apple Silicon", clean)
        original = self.path.read_bytes()
        for profile in (
            dict(clean, installation="pass\n/private/log"),
            {**clean, "unexpected": "pass"},
        ):
            with self.assertRaises(ValueError):
                self.store.save("macOS Apple Silicon", profile)
            self.assertEqual(self.path.read_bytes(), original)

    def test_failed_atomic_write_preserves_existing_snapshot(self):
        self.store.save("Windows x64", empty_results())
        original = self.path.read_bytes()
        edited = empty_results()
        edited["obs_capture"] = "pass"
        with patch("anything_plays.hardware_acceptance_progress.write_json_atomically",
                   side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                self.store.save("Windows x64", edited)
        self.assertEqual(self.path.read_bytes(), original)

    def test_legacy_or_malicious_unexpected_data_never_creates_false_passes(self):
        self.path.write_text(json.dumps({
            "format": FORMAT, "version": VERSION, "platform": "Other / unspecified",
            "results": dict.fromkeys(empty_results(), "pass"), "certified": True,
        }), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load()


class RealTkProgressTests(unittest.TestCase):
    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
            self.root.withdraw()
        except Exception:
            self.skipTest("No actual Tk display on this runner.")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.root.destroy)
        self.app = SimpleNamespace(
            root=self.root,
            preferences_path=Path(self.temp.name) / "preferences.json",
        )

    @staticmethod
    def descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from RealTkProgressTests.descendants(child)

    def test_local_save_restore_reset_and_export_are_explicit(self):
        from tkinter import ttk
        from anything_plays.ui_hardware_acceptance import show_hardware_acceptance

        window = show_hardware_acceptance(self.app)
        buttons = {w.cget("text"): w for w in self.descendants(window)
                   if isinstance(w, ttk.Button)}
        combos = [w for w in self.descendants(window) if isinstance(w, ttk.Combobox)]
        self.assertEqual(len(combos), len(CHECKS) + 1)
        combos[0].set("Windows x64")
        combos[1].set("Pass — I observed this")
        target = self.app.preferences_path.with_name("physical_acceptance_progress.json")
        self.assertFalse(target.exists())  # Changing a combobox never writes
        buttons["Save progress locally"].invoke()
        self.assertTrue(target.exists())
        self.assertEqual(json.loads(target.read_text())["platform"], "Windows x64")
        buttons["Reset all"].invoke()
        self.assertEqual(combos[1].get(), "Not tested")
        buttons["Load saved progress"].invoke()
        self.assertEqual(combos[1].get(), "Pass — I observed this")
        buttons["Copy safe hardware report"].invoke()
        self.assertEqual(json.loads(self.root.clipboard_get())["totals"]["pass"], 1)
        buttons["Close"].invoke()

        reopened = show_hardware_acceptance(self.app)
        restored = [w for w in self.descendants(reopened) if isinstance(w, ttk.Combobox)]
        self.assertEqual(restored[0].get(), "Windows x64")
        self.assertEqual(restored[1].get(), "Pass — I observed this")
        reopened.destroy()

    def test_corrupt_file_does_not_overwrite_or_show_fake_pass(self):
        from tkinter import ttk
        from anything_plays.ui_hardware_acceptance import show_hardware_acceptance
        path = self.app.preferences_path.with_name("physical_acceptance_progress.json")
        path.write_text("{", encoding="utf-8")
        window = show_hardware_acceptance(self.app)
        combos = [w for w in self.descendants(window) if isinstance(w, ttk.Combobox)]
        self.assertEqual(combos[1].get(), "Not tested")
        self.assertEqual(path.read_text(encoding="utf-8"), "{")
        window.destroy()


if __name__ == "__main__":
    unittest.main()
