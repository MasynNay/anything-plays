"""Portable recipes preserve generated observations, not local metadata."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anything_plays.movement_recipe_exchange import (
    FORMAT, VERSION, MAX_BYTES, decode_recipe, encode_recipe,
    export_recipe, read_recipe, recipe_summary,
)
from anything_plays.movement_recipe_store import MovementRecipeStore
from anything_plays.movement_recipes import parse_recipe


class RecipeExchangeTests(unittest.TestCase):
    def test_roundtrip_and_exact_metadata_allowlist(self):
        text = ".25,.5|-|2\n.25,.5|-|3\n-|-|1\n.5,.5|.5,.5|2"
        data = encode_recipe(text)
        document = json.loads(data)
        self.assertEqual(set(document), {"format", "version", "recipe"})
        self.assertEqual(document["format"], FORMAT)
        self.assertEqual(document["version"], VERSION)
        loaded = decode_recipe(data)
        self.assertEqual([p for _, p in parse_recipe(loaded)],
                         [p for _, p in parse_recipe(text)])
        self.assertEqual(recipe_summary(loaded), (8, 7, 2))

    def test_strict_schema_rejects_unknown_metadata_and_bad_versions(self):
        valid = {"format": FORMAT, "version": VERSION, "recipe": "-|-|1"}
        for changed in ({"name": "local"}, {"path": "/private"}, {"version": True},
                        {"version": 2}, {"format": "other"}, {"recipe": []},
                        {"recipe": "-|-|65"}, {"recipe": "nan,0|-|1"}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                decode_recipe(json.dumps(dict(valid, **changed)).encode())

    def test_duplicate_keys_bad_encoding_and_size(self):
        duplicate = b'{"format":"x","format":"y","version":1,"recipe":"-|-|1"}'
        for data in (duplicate, b"\xff", b"x" * (MAX_BYTES + 1),
                     b"[]" , b"{" * 1200, "not bytes"):
            with self.subTest(data=type(data)), self.assertRaises(ValueError):
                decode_recipe(data)

    def test_export_does_not_overwrite_or_create_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "share.aprecipe.json"
            export_recipe(path, "-|-|2")
            original = path.read_bytes()
            self.assertEqual(read_recipe(path), "- | - | 2")
            with self.assertRaises(FileExistsError):
                export_recipe(path, "-|-|3")
            self.assertEqual(path.read_bytes(), original)
            invalid = Path(tmp) / "invalid.aprecipe.json"
            with self.assertRaises(ValueError):
                export_recipe(invalid, "-|-|65")
            self.assertFalse(invalid.exists())
            wrong = Path(tmp) / "preferences.json"
            with self.assertRaises(ValueError):
                export_recipe(wrong, "-|-|1")
            self.assertFalse(wrong.exists())

    def test_failed_export_cleans_new_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "share.aprecipe.json"
            with patch("anything_plays.movement_recipe_exchange.os.fsync",
                       side_effect=OSError("disk error")):
                with self.assertRaises(OSError):
                    export_recipe(path, "-|-|1")
            self.assertFalse(path.exists())

    def test_bounded_file_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "large.aprecipe.json"
            path.write_bytes(b"x" * (MAX_BYTES + 1))
            with self.assertRaises(ValueError):
                read_recipe(path)


class RecipeExchangeTkTests(unittest.TestCase):
    def test_actual_import_preview_cancel_confirm_export_and_no_store_changes(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_movement_recipe_library import build_recipe_library
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        store = MovementRecipeStore(base / "local.json")
        store.save("Private label", "-|-|1")
        original = store.path.read_bytes()
        incoming = base / "incoming.aprecipe.json"
        export_recipe(incoming, ".5,.5|-|3")
        outgoing = base / "outgoing.aprecipe.json"
        field = tk.Text(root)
        field.pack()
        field.insert("1.0", "-|-|2")
        message = tk.StringVar(root)
        panel = build_recipe_library(root, field, message, store)

        def descendants(w):
            for child in w.winfo_children():
                yield child
                yield from descendants(child)

        buttons = {w.cget("text"): w for w in descendants(panel) if isinstance(w, ttk.Button)}
        with patch("anything_plays.ui_movement_recipe_library.filedialog.askopenfilename",
                   return_value=str(incoming)):
            with patch("anything_plays.ui_movement_recipe_library.messagebox.askyesno",
                       return_value=False) as preview:
                buttons["Import draft…"].invoke()
                self.assertIn("3 observations", preview.call_args.args[1])
                self.assertEqual(field.get("1.0", "end-1c"), "-|-|2")
            with patch("anything_plays.ui_movement_recipe_library.messagebox.askyesno",
                       return_value=True):
                buttons["Import draft…"].invoke()
                self.assertEqual(field.get("1.0", "end-1c"), "0.5,0.5 | - | 3")
        with patch("anything_plays.ui_movement_recipe_library.filedialog.asksaveasfilename",
                   return_value=str(outgoing)):
            buttons["Export draft…"].invoke()
            self.assertEqual(read_recipe(outgoing), "0.5,0.5 | - | 3")
            buttons["Export draft…"].invoke()
            self.assertIn("never replaced", message.get())
        self.assertEqual(store.path.read_bytes(), original)
        self.assertNotIn(b"Private label", outgoing.read_bytes())


if __name__ == "__main__":
    unittest.main()
