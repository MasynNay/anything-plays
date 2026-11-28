"""Real Tk integration for the named control preset workflow (no ROM or camera)."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from unittest.mock import Mock, patch
import unittest

from anything_plays.named_presets import NamedPresetStore
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import ProfileStore, default_for
from anything_plays.ui_profiles import ProfilesMixin
from anything_plays.ui_theme import ThemeMixin
from anything_plays.ui_named_presets import layout_preview
from anything_plays.system_profiles import DISABLED_MAPPING


class Harness(ProfilesMixin):
    THEMES = ThemeMixin.THEMES

    def __init__(self, root, directory):
        self.root = root
        self.preferences_path = directory / "preferences.json"
        self.profile_store = ProfileStore(directory / "profiles.json", DEFAULT)
        self.system_key = tk.StringVar(root, "gba")
        self.theme_name = tk.StringVar(root, "Dark")
        self.status = tk.StringVar(root, "")
        self.cfg = default_for("gba", DEFAULT)
        self.cfg["zone_image"] = "/local-only/art.png"
        self.profile_store.put("gba", self.cfg)
        self.read_settings = Mock()
        self.refresh_settings = Mock()
        self.stop_controls = Mock()
        self.apply_theme = Mock()
        self.save_preferences = Mock(return_value=True)


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class LayoutPreviewTests(unittest.TestCase):
    def test_preview_uses_normalized_geometry_and_excludes_disabled_zones(self):
        profile = default_for("gba", DEFAULT)
        profile["mapping"]["A"] = "B"
        profile["mapping"]["B"] = DISABLED_MAPPING
        profile["zones"]["A"] = [0.1, 0.2, 0.4, 0.5]
        profile["shuffle_enabled"] = False
        profile["zone_image"] = "/private/image.png"
        preview = layout_preview("gba", profile)
        rows = {name: (action, rect) for name, action, rect in preview}
        self.assertEqual(rows["A"], ("B", (0.1, 0.2, 0.4, 0.5)))
        self.assertNotIn("B", rows)
        self.assertNotIn("Shuffle", rows)
        self.assertNotIn("private", repr(preview))

    def test_partial_portable_layout_uses_same_normalized_defaults(self):
        preview = layout_preview("gba", {"zones": {"A": [0, 0, 0.5, 0.5]},
                                         "mapping": {}})
        rows = {name: rect for name, _, rect in preview}
        self.assertEqual(rows["A"], (0, 0, 0.5, 0.5))
        self.assertIn("Start", rows)
        self.assertIn("Shuffle", rows)


@unittest.skipUnless(os.environ.get("DISPLAY"),
                     "Real Tk preset window needs a graphical display")
class NamedPresetWindowTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Harness(self.root, Path(temp.name))
        self.window = self.app.open_named_presets()
        self.root.update_idletasks()
        self.store = NamedPresetStore(
            self.app.preferences_path.with_name("named-control-presets.json"),
            self.app.THEMES,
        )

    def button(self, label):
        return next(w for w in descendants(self.window)
                    if isinstance(w, ttk.Button) and w.cget("text") == label)

    def test_independent_secondary_editor_applies_and_undoes_mapping(self):
        from anything_plays.ui_secondary_mapping import show_secondary_mapping
        from anything_plays.system_profiles import BUTTONS_BY_SYSTEM
        self.app.mapping_vars = {name: tk.StringVar(self.root, name)
                                 for name in BUTTONS_BY_SYSTEM["gba"]}
        editor = show_secondary_mapping(self.app)
        check = next(w for w in descendants(editor) if isinstance(w, ttk.Checkbutton))
        check.invoke()
        combos = [w for w in descendants(editor) if isinstance(w, ttk.Combobox)]
        combos[BUTTONS_BY_SYSTEM["gba"].index("A")].set("B")
        apply = next(w for w in descendants(editor)
                     if isinstance(w, ttk.Button) and w.cget("text") == "Apply mappings")
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=False):
            apply.invoke()
        self.assertNotIn("mapping2", self.app.cfg)
        self.app.stop_controls.assert_not_called()
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=True):
            apply.invoke()
        self.assertEqual(self.app.cfg["mapping2"]["A"], "B")
        self.assertEqual(self.app.cfg["mapping"]["A"], "A")
        self.assertEqual(self.app.cfg["zone_image"], "/local-only/art.png")
        self.app.stop_controls.assert_called_once()
        self.app.undo_profile_import()
        self.assertNotIn("mapping2", self.app.cfg)

    def test_independent_secondary_geometry_editor_drag_apply_and_undo(self):
        from anything_plays.ui_secondary_zones import show_secondary_zones
        import copy
        old_zones = copy.deepcopy(self.app.cfg["zones"])
        # Transient children of a withdrawn root never map on X11.
        # Map the parent and process actual window events before dragging.
        self.root.deiconify()
        self.root.update()
        editor = show_secondary_zones(self.app)
        self.root.update()
        self.assertTrue(editor.winfo_viewable())
        check = next(w for w in descendants(editor) if isinstance(w, ttk.Checkbutton))
        check.invoke()
        combo = next(w for w in descendants(editor) if isinstance(w, ttk.Combobox))
        combo.set("A")
        canvas = next(w for w in descendants(editor) if isinstance(w, tk.Canvas))
        width, height = canvas.winfo_width(), canvas.winfo_height()
        self.assertGreater(width, 100)
        self.assertGreater(height, 100)
        canvas.event_generate("<ButtonPress-1>", x=round(width*.2), y=round(height*.2))
        canvas.event_generate("<ButtonRelease-1>", x=round(width*.6), y=round(height*.7))
        apply = next(w for w in descendants(editor)
                     if isinstance(w, ttk.Button) and w.cget("text") == "Apply geometry")
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=True):
            apply.invoke()
        self.assertEqual(self.app.cfg["zones"], old_zones)
        rect = self.app.cfg["zones2"]["A"]
        for actual, expected in zip(rect, (.2,.2,.6,.7)):
            self.assertAlmostEqual(actual, expected, delta=.01)
        self.app.stop_controls.assert_called_once()
        self.app.undo_profile_import()
        self.assertNotIn("zones2", self.app.cfg)
        self.assertEqual(self.app.cfg["zones"], old_zones)

    def test_tracking_stabilization_confirmation_cancel_apply_and_undo(self):
        from anything_plays.ui_tracking_panel import _configure_press_confirmation
        with patch("tkinter.simpledialog.askinteger", return_value=None):
            _configure_press_confirmation(self.app)
        self.app.stop_controls.assert_not_called()
        with patch("tkinter.simpledialog.askinteger", return_value=3), patch(
                "anything_plays.ui_profiles.messagebox.askyesno", return_value=False):
            _configure_press_confirmation(self.app)
        self.assertNotIn("press_confirmation_frames", self.app.cfg)
        self.app.stop_controls.assert_not_called()
        with patch("tkinter.simpledialog.askinteger", return_value=3), patch(
                "anything_plays.ui_profiles.messagebox.askyesno", return_value=True):
            _configure_press_confirmation(self.app)
        self.assertEqual(self.app.cfg["press_confirmation_frames"], 3)
        self.app.stop_controls.assert_called_once()
        self.app.undo_profile_import()
        self.assertNotIn("press_confirmation_frames", self.app.cfg)

    def test_secondary_detection_editor_sample_apply_and_undo(self):
        import numpy as np
        from anything_plays.ui_secondary_detection import show_secondary_detection
        self.app.tolerance = tk.IntVar(self.root,20)
        self.app.min_area = tk.IntVar(self.root,120)
        self.app.multi_fish_enabled = tk.BooleanVar(self.root,False)
        self.app.frame = np.zeros((120,160,3),dtype=np.uint8)
        self.app.frame[15:55,15:55] = (0,0,255)
        self.app.frame[15:55,90:130] = (180,30,255)
        before = self.app.frame.copy()
        editor = show_secondary_detection(self.app)
        action = lambda label: next(w for w in descendants(editor)
                     if isinstance(w,ttk.Button) and w.cget("text") == label)
        action("Copy primary").invoke()
        spins = [w for w in descendants(editor) if isinstance(w,ttk.Spinbox)]
        spins[0].set(8)
        spins[1].set(200)
        spins[2].set(3)
        action("Analyze sample").invoke()
        statuses = [str(w.cget("text")) for w in descendants(editor)
                    if isinstance(w,ttk.Label)]
        self.assertTrue(any("Secondary with proposed settings: 1" in s for s in statuses))
        np.testing.assert_array_equal(self.app.frame,before)
        self.assertNotIn("secondary_detection",self.app.cfg)
        self.app.stop_controls.assert_not_called()
        self.app.save_preferences.assert_not_called()
        with patch("anything_plays.ui_profiles.messagebox.askyesno",return_value=False):
            action("Apply tuning").invoke()
        self.assertNotIn("secondary_detection",self.app.cfg)
        with patch("anything_plays.ui_profiles.messagebox.askyesno",return_value=True):
            action("Apply tuning").invoke()
        self.assertEqual(self.app.cfg["secondary_detection"],
                         {"tolerance":8,"min_area":200,"max_targets":3})
        self.assertEqual(self.app.cfg["tolerance"],20)
        self.assertEqual(self.app.cfg["min_area"],120)
        self.app.stop_controls.assert_called_once()
        self.app.undo_profile_import()
        self.assertNotIn("secondary_detection",self.app.cfg)

    def test_save_apply_undo_and_delete_numeric_label(self):
        self.app.cfg["tolerance"] = 14
        with patch("anything_plays.ui_named_presets.simpledialog.askstring",
                   return_value="001"):
            self.button("Save current").invoke()
        self.assertEqual(self.store.list("gba"), ("001",))
        maps = [w for w in descendants(self.window) if isinstance(w, tk.Canvas)]
        self.assertEqual(len(maps), 2)
        self.assertTrue(all(canvas.find_all() for canvas in maps))
        self.app.cfg["tolerance"] = 33
        self.app.profile_store.put("gba", self.app.cfg)
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=True):
            self.button("Apply selected").invoke()
        self.assertEqual(self.app.cfg["tolerance"], 14)
        self.assertEqual(self.app.cfg["zone_image"], "/local-only/art.png")
        self.app.stop_controls.assert_called_once()
        self.app.undo_profile_import()
        self.assertEqual(self.app.cfg["tolerance"], 33)
        with patch("anything_plays.ui_named_presets.messagebox.askyesno",
                   return_value=True):
            self.button("Delete selected").invoke()
        self.assertEqual(self.store.list("gba"), ())
        self.assertEqual(self.app.cfg["tolerance"], 33)

    def test_cancel_apply_and_console_switch_do_not_stop_controls(self):
        with patch("anything_plays.ui_named_presets.simpledialog.askstring",
                   return_value="Layout"):
            self.button("Save current").invoke()
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=False):
            self.button("Apply selected").invoke()
        self.app.stop_controls.assert_not_called()
        self.app.system_key.set("gb")
        self.button("Apply selected").invoke()
        self.app.stop_controls.assert_not_called()
        self.assertEqual(self.store.list("gba"), ("Layout",))

    def test_export_and_import_are_read_only_on_active_profile(self):
        with patch("anything_plays.ui_named_presets.simpledialog.askstring",
                   return_value="Layout"):
            self.button("Save current").invoke()
        path = self.app.preferences_path.with_name("export.json")
        with patch("anything_plays.ui_named_presets.filedialog.asksaveasfilename",
                   return_value=str(path)):
            self.button("Export selected").invoke()
        self.assertTrue(path.is_file())
        self.assertNotIn("Layout", path.read_text(encoding="utf-8"))
        with (
            patch("anything_plays.ui_named_presets.filedialog.askopenfilename",
                  return_value=str(path)),
            patch("anything_plays.ui_named_presets.simpledialog.askstring",
                  return_value="Imported"),
        ):
            self.button("Import to library").invoke()
        self.assertEqual(self.store.list("gba"), ("Imported", "Layout"))
        self.app.stop_controls.assert_not_called()
        self.app.save_preferences.assert_not_called()

    def test_built_in_layout_preview_save_and_apply_are_explicit(self):
        self.app.cfg["rgb"] = [12, 34, 56]
        self.app.cfg["tolerance"] = 42
        self.app.profile_store.put("gba", self.app.cfg)
        self.button("Built-in layouts").invoke()
        browser = self.window._built_in_layouts_window
        combo = next(w for w in descendants(browser) if isinstance(w, ttk.Combobox))
        combo.set("Two large action zones")
        combo.event_generate("<<ComboboxSelected>>")
        self.root.update_idletasks()
        self.app.stop_controls.assert_not_called()
        self.assertEqual(self.store.list("gba"), ())
        action = lambda label: next(w for w in descendants(browser)
                                    if isinstance(w, ttk.Button) and w.cget("text") == label)
        with patch("anything_plays.ui_named_presets.simpledialog.askstring",
                   return_value="Two action controls"):
            action("Save to library").invoke()
        self.assertEqual(self.store.list("gba"), ("Two action controls",))
        self.assertEqual(self.app.cfg["mapping"]["Up"], "Up")
        self.app.stop_controls.assert_not_called()
        # A newly edited tracking value must be retained when applying.
        self.app.cfg["tolerance"] = 47
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=True):
            action("Apply layout").invoke()
        self.assertEqual(self.app.cfg["mapping"]["Up"], DISABLED_MAPPING)
        self.assertEqual(self.app.cfg["mapping"]["A"], "A")
        self.assertEqual(self.app.cfg["rgb"], [12, 34, 56])
        self.assertEqual(self.app.cfg["tolerance"], 47)
        self.assertEqual(self.app.cfg["zone_image"], "/local-only/art.png")
        self.app.undo_profile_import()
        self.assertEqual(self.app.cfg["mapping"]["Up"], "Up")
        self.assertEqual(self.app.cfg["tolerance"], 47)

    def test_built_in_browser_rejects_console_change_and_cancel(self):
        self.button("Built-in layouts").invoke()
        browser = self.window._built_in_layouts_window
        apply = next(w for w in descendants(browser)
                     if isinstance(w, ttk.Button) and w.cget("text") == "Apply layout")
        with patch("anything_plays.ui_profiles.messagebox.askyesno", return_value=False):
            apply.invoke()
        self.app.stop_controls.assert_not_called()
        self.app.system_key.set("gb")
        apply.invoke()
        self.app.stop_controls.assert_not_called()
        self.assertEqual(self.store.list("gba"), ())

    def test_exchange_uses_generic_labels_and_imports_without_applying(self):
        self.store.save("gba", "Private room name", default_for("gba", DEFAULT))
        self.store.save("snes", "Private other name", default_for("snes", DEFAULT))
        self.button("Preset exchange").invoke()
        exchange = self.window._preset_exchange_window
        tree = next(w for w in descendants(exchange) if isinstance(w, ttk.Treeview))
        tree.selection_set(tree.get_children())
        action = lambda label: next(w for w in descendants(exchange)
                                    if isinstance(w, ttk.Button) and w.cget("text") == label)
        path = self.app.preferences_path.with_name("collection.json")
        with (
            patch("anything_plays.ui_preset_exchange.messagebox.askyesno", return_value=True),
            patch("anything_plays.ui_preset_exchange.filedialog.asksaveasfilename",
                  return_value=str(path)),
        ):
            action("Export selected").invoke()
        self.assertTrue(path.is_file())
        self.assertNotIn("Private", path.read_text(encoding="utf-8"))
        with patch("anything_plays.ui_preset_exchange.filedialog.askopenfilename",
                   return_value=str(path)):
            action("Open collection").invoke()
        tree.selection_set(tree.get_children())
        with patch("anything_plays.ui_preset_exchange.messagebox.askyesno", return_value=True):
            action("Import selected").invoke()
        self.assertEqual(self.store.list("gba"), ("Layout 1", "Private room name"))
        self.assertEqual(self.store.list("snes"), ("Layout 1", "Private other name"))
        self.app.stop_controls.assert_not_called()
        self.app.save_preferences.assert_not_called()

    def test_exchange_cancel_and_conflict_leave_library_unchanged(self):
        from anything_plays.preset_exchange import write_collection
        from anything_plays.portable_profiles import make_bundle
        self.store.save("gba", "Existing", default_for("gba", DEFAULT))
        changed = default_for("gba", DEFAULT)
        changed["tolerance"] = 33
        path = self.app.preferences_path.with_name("incoming.json")
        write_collection(path, [
            {"label": "New", "bundle": make_bundle("gb", default_for("gb", DEFAULT))},
            {"label": "Existing", "bundle": make_bundle("gba", changed)},
        ], self.app.THEMES)
        self.button("Preset exchange").invoke()
        exchange = self.window._preset_exchange_window
        action = lambda label: next(w for w in descendants(exchange)
                                    if isinstance(w, ttk.Button) and w.cget("text") == label)
        with patch("anything_plays.ui_preset_exchange.filedialog.askopenfilename",
                   return_value=str(path)):
            action("Open collection").invoke()
        tree = next(w for w in descendants(exchange) if isinstance(w, ttk.Treeview))
        tree.selection_set(tree.get_children())
        prior = self.store.path.read_bytes()
        for confirm in (False, True):
            with patch("anything_plays.ui_preset_exchange.messagebox.askyesno",
                       return_value=confirm):
                action("Import selected").invoke()
            self.assertEqual(self.store.path.read_bytes(), prior)
        self.assertEqual(self.store.list("gb"), ())
        self.app.stop_controls.assert_not_called()

    def test_reopening_raises_existing_window_and_close_releases_it(self):
        self.assertIsNone(self.app.open_named_presets())
        self.assertIs(self.app._named_presets_window, self.window)
        self.button("Close").invoke()
        self.assertIsNone(self.app._named_presets_window)


if __name__ == "__main__":
    unittest.main()
