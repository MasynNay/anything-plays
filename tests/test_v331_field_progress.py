"""Bounded, local-only manual QA progress: validation, safe writes and Tk UI."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from anything_plays import field_build
from anything_plays.hardware_acceptance import CHECKS, empty_results
from anything_plays.hardware_acceptance_progress import (
    LocalAcceptanceProgress, MAX_PROGRESS_BYTES, FORMAT, VERSION,
)

BUILD = field_build.identity("linux-x64", "a" * 40, "101", "1")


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

    def test_renamed_progress_cannot_credit_another_build_or_generic_session(self):
        original = self.path.with_name(field_build.stem(BUILD) + ".json")
        bound = LocalAcceptanceProgress(original, build=BUILD)
        observations = dict(empty_results(), installation="pass", obs_capture="fail")
        bound.save("Linux x64", observations)
        self.assertEqual(bound.load(), ("Linux x64", observations))
        raw = original.read_bytes()
        self.assertLessEqual(len(raw), MAX_PROGRESS_BYTES)
        self.assertEqual(json.loads(raw)["field_build"], BUILD)
        self.path.write_bytes(raw)
        with self.assertRaises(ValueError):
            self.store.load()
        for change in ({"attempt": "2"}, {"run": "102"}, {"source_sha": "b" * 40},
                       {"target": "windows-x64"}):
            with self.subTest(change=change):
                other = dict(BUILD, **change)
                copied = original.with_name(field_build.stem(other) + ".json")
                copied.write_bytes(raw)
                with self.assertRaises(ValueError):
                    LocalAcceptanceProgress(copied, build=other).load()
                self.assertEqual(copied.read_bytes(), raw)

    def test_unbound_legacy_and_malformed_data_never_become_field_results(self):
        field = LocalAcceptanceProgress(self.path, build=BUILD)
        results = dict(empty_results(), camera_permission="pass")
        self.store.save("Linux x64", results)
        legacy = self.path.read_bytes()
        with self.assertRaises(ValueError):
            field.load()
        with self.assertRaises(ValueError):
            field.save("Windows x64", results)
        self.assertEqual(self.path.read_bytes(), legacy)
        self.assertEqual(self.store.load(), ("Linux x64", results))
        field.save("Linux x64", results)
        document = json.loads(self.path.read_bytes())
        for changes in ({"version": 2.0}, {"field_build": dict(BUILD, device="private")},
                        {"field_build": dict(BUILD, version="3.3.0")}, {"platform": "Windows x64"}):
            with self.subTest(changes=changes):
                self.path.write_text(json.dumps(dict(document, **changes)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    field.load()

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

    def controls(self):
        from tkinter import ttk
        from anything_plays.ui_hardware_acceptance import show_hardware_acceptance
        window = show_hardware_acceptance(self.app)
        buttons = {w.cget("text"): w for w in self.descendants(window)
                   if isinstance(w, ttk.Button)}
        combos = [w for w in self.descendants(window) if isinstance(w, ttk.Combobox)]
        return window, buttons, combos

    @patch.object(field_build, "installed_build", return_value=BUILD)
    @patch("tkinter.messagebox.askyesnocancel")
    def test_close_can_cancel_retry_failed_save_and_reopen_same_build(self, ask, _build):
        window, buttons, combos = self.controls()
        target = self.app.preferences_path.with_name(field_build.stem(BUILD) + ".json")
        combos[1].set("Pass — I observed this")
        ask.return_value = None
        self.root.tk.call(window.protocol("WM_DELETE_WINDOW"))
        self.assertIs(self.app._hardware_acceptance_window, window)
        self.assertFalse(target.exists())
        ask.return_value = True
        with patch.object(LocalAcceptanceProgress, "save", side_effect=OSError("disk full")):
            buttons["Close"].invoke()
        self.assertTrue(window.winfo_exists())
        self.assertEqual(combos[1].get(), "Pass — I observed this")
        self.assertFalse(target.exists())
        buttons["Close"].invoke()
        self.assertIsNone(self.app._hardware_acceptance_window)
        self.assertEqual(json.loads(target.read_bytes())["field_build"], BUILD)
        _, buttons, combos = self.controls()
        self.assertEqual(combos[1].get(), "Pass — I observed this")
        buttons["Close"].invoke()
        self.assertEqual(ask.call_count, 3)

    @patch("tkinter.messagebox.askyesnocancel", return_value=False)
    def test_discard_only_drops_unsaved_edits_and_reverting_never_prompts(self, ask):
        _, buttons, combos = self.controls()
        combos[0].set("Linux x64")
        buttons["Save progress locally"].invoke()
        combos[0].set("Windows x64")
        buttons["Close"].invoke()
        self.assertIsNone(self.app._hardware_acceptance_window)
        _, buttons, combos = self.controls()
        self.assertEqual(combos[0].get(), "Linux x64")
        combos[1].set("Fail — needs work")
        combos[1].set("Not tested")
        buttons["Close"].invoke()
        ask.assert_called_once()

    @patch("tkinter.messagebox.askokcancel", side_effect=[False, True])
    def test_no_storage_allows_copy_before_discard(self, ask):
        self.app.preferences_path = None
        window, buttons, combos = self.controls()
        combos[1].set("Fail — needs work")
        buttons["Close"].invoke()
        self.assertTrue(window.winfo_exists())
        buttons["Copy safe hardware report"].invoke()
        self.assertEqual(json.loads(self.root.clipboard_get())["totals"]["fail"], 1)
        buttons["Close"].invoke()
        self.assertIsNone(self.app._hardware_acceptance_window)
        self.assertEqual(ask.call_count, 2)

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
