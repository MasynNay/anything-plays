"""Named movement recipe storage and explicit GUI actions."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anything_plays.movement_recipe_store import (
    FORMAT, VERSION, MAX_RECIPES, MAX_LIBRARY_BYTES, MovementRecipeStore,
    canonical_recipe, validate_name,
)
from anything_plays.movement_recipes import parse_recipe


class RecipeStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "recipes.json"
        self.store = MovementRecipeStore(self.path)

    def test_empty_read_does_not_create_file(self):
        self.assertEqual(self.store.list(), ())
        self.assertFalse(self.path.exists())

    def test_roundtrip_canonical_positions_and_order(self):
        text = "0.2,0.3|-|2\n0.2,0.3|-|3\n-|-|1"
        self.store.save("Zeta", text)
        self.store.save("Alpha", "-|-|1")
        reopened = MovementRecipeStore(self.path)
        self.assertEqual(reopened.list(), ("Alpha", "Zeta"))
        saved = reopened.get("Zeta")
        self.assertEqual(saved, "0.2,0.3 | - | 5\n- | - | 1")
        self.assertEqual([p for _, p in parse_recipe(text)],
                         [p for _, p in parse_recipe(saved)])

    def test_duplicate_needs_explicit_replacement(self):
        self.store.save("Test", "-|-|1")
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.store.save("test", "-|-|2")
        self.assertEqual(self.path.read_bytes(), original)
        self.store.save("test", "-|-|2", replace=True)
        self.assertEqual(self.store.list(), ("test",))
        self.assertEqual(len(parse_recipe(self.store.get("test"))), 2)

    def test_invalid_inputs_preserve_previous_bytes(self):
        self.store.save("Good", "-|-|1")
        original = self.path.read_bytes()
        for name, text in (("", "-|-|1"), ("bad\nname", "-|-|1"),
                           ("Good", "-|-|65"), ("Bad", "not a recipe")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.store.save(name, text, replace=True)
        self.assertEqual(self.path.read_bytes(), original)

    def test_capacity_allows_replacement_but_not_new_entries(self):
        for i in range(MAX_RECIPES):
            self.store.save(f"Recipe {i}", "-|-|1")
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.store.save("Extra", "-|-|1")
        self.assertEqual(self.path.read_bytes(), original)
        self.store.save("Recipe 0", "-|-|2", replace=True)
        self.assertEqual(len(self.store.list()), MAX_RECIPES)

    def test_corruption_is_never_overwritten(self):
        docs = [
            b"broken",
            b'{"format":"x","format":"y","version":1,"recipes":{}}',
            json.dumps({"format": FORMAT, "version": True, "recipes": {}}).encode(),
            json.dumps({"format": FORMAT, "version": VERSION,
                        "recipes": {"A": "-|-|1", "a": "-|-|1"}}).encode(),
            json.dumps({"format": FORMAT, "version": VERSION,
                        "recipes": {"A": "-|-|65"}}).encode(),
            b"x" * (MAX_LIBRARY_BYTES + 1),
        ]
        for raw in docs:
            with self.subTest(raw=raw[:60]):
                self.path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    self.store.list()
                with self.assertRaises(ValueError):
                    self.store.save("Good", "-|-|1")
                with self.assertRaises(ValueError):
                    self.store.delete("A")
                self.assertEqual(self.path.read_bytes(), raw)

    def test_atomic_replace_failure_preserves_file_and_cleans_temp(self):
        self.store.save("Good", "-|-|1")
        original = self.path.read_bytes()
        with patch("anything_plays.atomic_storage.os.replace", side_effect=OSError("fail")):
            with self.assertRaises(OSError):
                self.store.save("Good", "-|-|2", replace=True)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_delete_is_explicit_and_preserves_others(self):
        self.store.save("One", "-|-|1")
        self.store.save("Two", "-|-|2")
        with self.assertRaises(ValueError):
            self.store.delete("Missing")
        self.store.delete("One")
        self.assertEqual(self.store.list(), ("Two",))


class RecipeLibraryTkTests(unittest.TestCase):
    def test_save_load_cancel_replace_and_remove(self):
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
        store = MovementRecipeStore(Path(tmp.name) / "recipes.json")
        field = tk.Text(root)
        field.pack()
        field.insert("1.0", "-|-|2")
        panel = build_recipe_library(root, field, tk.StringVar(root), store)
        def descendants(w):
            for child in w.winfo_children():
                yield child
                yield from descendants(child)
        buttons = {w.cget("text"): w for w in descendants(panel)
                   if isinstance(w, ttk.Button)}
        with patch("anything_plays.ui_movement_recipe_library.simpledialog.askstring",
                   return_value="Test"):
            buttons["Save as…"].invoke()
            self.assertEqual(store.list(), ("Test",))
            field.delete("1.0", "end")
            field.insert("1.0", "-|-|3")
            with patch("anything_plays.ui_movement_recipe_library.messagebox.askyesno",
                       return_value=False):
                buttons["Save as…"].invoke()
                buttons["Load"].invoke()
                buttons["Remove"].invoke()
            self.assertEqual(store.get("Test"), "- | - | 2")
            self.assertEqual(field.get("1.0", "end-1c"), "-|-|3")
            with patch("anything_plays.ui_movement_recipe_library.messagebox.askyesno",
                       return_value=True):
                buttons["Load"].invoke()
                self.assertEqual(field.get("1.0", "end-1c"), "- | - | 2")
                buttons["Remove"].invoke()
            self.assertEqual(store.list(), ())
            self.assertEqual(field.get("1.0", "end-1c"), "- | - | 2")


if __name__ == "__main__":
    unittest.main()
