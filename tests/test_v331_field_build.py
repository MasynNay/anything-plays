"""The field checklist is specific to the installed candidate and build attempt."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from anything_plays import field_build as field
from anything_plays.hardware_acceptance import empty_results

BUILD = field.identity("linux-x64","a"*40,"12345","1")


class FieldTests(unittest.TestCase):
    def test_progress_does_not_follow_another_build(self):
        keys = {field.stem(dict(BUILD, **change)) for change in (
            {}, dict(attempt="2"), dict(source_sha="b"*40),dict(run="555"),dict(target="macos-arm64"))}
        self.assertEqual(len(keys),5)

    def test_refuse_wrong_target_duplicate_mixed_and_unsafe_labels(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/field.MARKER
            path.write_text(json.dumps(BUILD))
            self.assertEqual(field.read_marker(path,"linux-x64"),BUILD)
            with self.assertRaises(ValueError):
                field.read_marker(path,"macos-x64")
            path.write_text('{"attempt":"1",'+json.dumps(BUILD)[1:])
            with self.assertRaises(ValueError):
                field.read_marker(path,"linux-x64")
            for bad in [dict(run=".."),dict(attempt=1),dict(version="3.3.0"),
                        dict(target="win"),dict(path="/home/private"),dict(source_sha="abc")]:
                with self.assertRaises(ValueError):
                    field.validate(dict(BUILD,**bad))

    def test_export_allowlist_and_no_clobber(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"observations.json"
            results = empty_results()
            field.export_new(path,BUILD,"Linux x64",results)
            report = json.loads(path.read_bytes())
            self.assertEqual(report["field_build"],BUILD)
            self.assertFalse(report["release_signed_off"])
            self.assertEqual(report["totals"]["pass"],0)
            with self.assertRaises(FileExistsError):
                field.export_new(path,BUILD,"Linux x64",results)
            with self.assertRaises(ValueError):
                field.observed(BUILD,"Windows x64",results)

    def test_field_dialog_never_inherits_legacy_progress(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_hardware_acceptance import show_hardware_acceptance
        from anything_plays.hardware_acceptance_progress import LocalAcceptanceProgress
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display unavailable")
        self.addCleanup(root.destroy)
        root.withdraw()
        def widgets(node):
            for item in node.winfo_children():
                yield item
                yield from widgets(item)
        with TemporaryDirectory() as tmp, patch.object(field,"installed_build",return_value=BUILD):
            base = Path(tmp)
            old = LocalAcceptanceProgress(base/"physical_acceptance_progress.json")
            old.save("Windows x64",dict(empty_results(),installation="pass"))
            app = SimpleNamespace(root=root, preferences_path=base/"preferences.json")
            window = show_hardware_acceptance(app)
            root.update_idletasks()
            combos = [w for w in widgets(window) if isinstance(w,ttk.Combobox)]
            self.assertEqual(combos[0].get(),"Linux x64")
            self.assertTrue(combos[0].instate(["disabled"]))
            self.assertEqual(combos[1].get(),"Not tested")
            combos[1].set("Fail — needs work")
            buttons = {w.cget("text"):w for w in widgets(window) if isinstance(w,ttk.Button)}
            buttons["Next untested"].invoke()
            root.update_idletasks()
            labels = [w.cget("text") for w in widgets(window) if isinstance(w, ttk.Label)]
            self.assertTrue(any("11 untested" in str(label) and "1 failed" in str(label) for label in labels))
            buttons["Save progress locally"].invoke()
            self.assertTrue((base/(field.stem(BUILD)+".json")).exists())
            self.assertEqual(old.load()[0],"Windows x64")
            report = base/"test.json"
            with patch("tkinter.filedialog.asksaveasfilename",return_value=str(report)):
                buttons["Export report…"].invoke()
            self.assertEqual(json.loads(report.read_bytes())["totals"]["fail"],1)
            buttons["Close"].invoke()
