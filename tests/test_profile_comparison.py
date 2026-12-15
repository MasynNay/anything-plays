"""Deterministic, detached comparison of two profiles and a real Tk report."""
import copy
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import os

from anything_plays.control_playground import ControlPlayground
from anything_plays.profile_comparison import RECIPES, MAX_STEPS, compare_profiles, recipe_positions
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import default_for


def model(**changes):
    profile = default_for("gba", DEFAULT)
    # Deliberate fixed fixture: the center maps to Start in every test.
    profile["zones"] = copy.deepcopy(DEFAULT["zones"])
    profile.update(changes)
    return ControlPlayground("gba", profile)


class ProfileComparisonTests(unittest.TestCase):
    def test_identical_profiles_have_no_differences(self):
        a = model()
        for recipe in RECIPES:
            with self.subTest(recipe=recipe):
                result = compare_profiles(a, a, recipe)
                self.assertEqual(result.different_steps, 0)
                self.assertEqual(result.port_differences, (0, 0))
                self.assertEqual(result.suppressions[0], result.suppressions[1])

    def test_fixed_positions_are_equal_and_bounded(self):
        a, b = model(), model(press_confirmation_frames=5)
        for recipe in RECIPES:
            result = compare_profiles(a, b, recipe)
            self.assertLessEqual(len(result.rows), MAX_STEPS)
            self.assertEqual(tuple((r.phase, r.positions) for r in result.rows),
                             recipe_positions(recipe))

    def test_confirmation_changes_results_and_releases(self):
        a = model(press_confirmation_frames=1, shuffle_enabled=False)
        b = model(press_confirmation_frames=5, shuffle_enabled=False)
        result = compare_profiles(a, b, "Intermittent target")
        self.assertGreater(result.different_steps, 0)
        self.assertEqual(result.port_differences[1], 0)
        for row in result.rows:
            if row.phase in ("Idle", "Lost"):
                self.assertEqual(row.left.confirmed, ((), ()))
                self.assertEqual(row.right.confirmed, ((), ()))

    def test_mapping_changes_are_visible(self):
        a = model(shuffle_enabled=False)
        mapping = dict(a.profile["mapping"], Start="A")
        b = model(shuffle_enabled=False, mapping=mapping)
        result = compare_profiles(a, b, "Intermittent target")
        self.assertGreater(result.different_steps, 0)

    def test_overlap_suppression_is_reported_independently(self):
        a = model(color2_enabled=True, color2_player="Player 1", cross_color_guard=False)
        b = model(color2_enabled=True, color2_player="Player 1", cross_color_guard=True)
        result = compare_profiles(a, b, "Two-target overlap")
        self.assertEqual(result.suppressions[0], 0)
        self.assertGreater(result.suppressions[1], 0)

    def test_comparison_never_advances_supplied_models(self):
        a, b = model(), model(press_confirmation_frames=3)
        before = copy.deepcopy((a.profile, b.profile))
        with patch.object(a, "step", side_effect=AssertionError("live A")), \
                patch.object(b, "step", side_effect=AssertionError("live B")):
            one = compare_profiles(a, b, RECIPES[0])
            two = compare_profiles(a, b, RECIPES[0])
        self.assertEqual(one, two)
        self.assertEqual((a.profile, b.profile), before)

    def test_mismatched_console_or_backend_rejected(self):
        a = model()
        for other in (SimpleNamespace(system="snes", embedded=True),
                      SimpleNamespace(system="gba", embedded=False)):
            with self.assertRaises(ValueError):
                compare_profiles(a, other, RECIPES[0])

    def test_custom_recipe_replays_same_points_and_releases(self):
        a = model(press_confirmation_frames=1, shuffle_enabled=False)
        b = model(press_confirmation_frames=5, shuffle_enabled=False)
        result = compare_profiles(a, b, "Custom recipe",
                                  custom_text="-|-|1\n.5,.5|-|5\n-|-|1")
        self.assertEqual(len(result.rows), 7)
        self.assertEqual(result.different_steps, 4)
        self.assertEqual(result.rows[-1].left.confirmed, ((), ()))
        self.assertEqual(result.rows[-1].right.confirmed, ((), ()))
        self.assertEqual(result.rows[1].positions, ((.5, .5), None))

    def test_invalid_recipe_rejected(self):
        with self.assertRaises(ValueError):
            compare_profiles(model(), model(), "unknown")


class ProfileComparisonTkTests(unittest.TestCase):
    def test_actual_window_runs_and_filters_observations(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_profile_comparison import show_profile_comparison
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(f"Tk unavailable: {exc}")
        self.addCleanup(root.destroy)
        root.withdraw()
        a = model()
        app = SimpleNamespace(preferences_path="preferences.json", THEMES={},
                              system_key=SimpleNamespace(get=lambda: "gba"),
                              _closing=False)
        with patch("anything_plays.ui_profile_comparison.snapshot_playground", return_value=a), \
                patch("anything_plays.ui_profile_comparison.NamedPresetStore") as store:
            store.return_value.list.return_value = ("Alternative",)
            store.return_value.get.return_value = {"profile": dict(a.profile, press_confirmation_frames=5)}
            win = show_profile_comparison(app, root)
            self.assertIs(show_profile_comparison(app, root), win)
            def descendants(w):
                for child in w.winfo_children():
                    yield child
                    yield from descendants(child)
            widgets = list(descendants(win))
            table = next(w for w in widgets if isinstance(w, ttk.Treeview))
            run = next(w for w in widgets if isinstance(w, ttk.Button)
                       and w.cget("text") == "Run comparison")
            run.invoke()
            self.assertEqual(len(table.get_children()), len(recipe_positions(RECIPES[0])))
            only = next(w for w in widgets if isinstance(w, ttk.Checkbutton))
            only.invoke()
            self.assertGreater(len(table.get_children()), 0)
            store.return_value.get.assert_called_once_with("gba", "Alternative")
            combos = [w for w in widgets if isinstance(w, ttk.Combobox)]
            combos[1].set("Current editor")
            run.invoke()
            self.assertEqual(len(table.get_children()), 0)
            store.return_value.get.assert_called_once()
            store.return_value.save.assert_not_called()
            # Exercise actual recipe editor, selection reset and replay.
            edit = next(w for w in widgets if isinstance(w, ttk.Button)
                        and w.cget("text") == "Edit custom recipe")
            edit.invoke()
            editor = win._custom_recipe_window
            editor_widgets = list(descendants(editor))
            field = next(w for w in editor_widgets if isinstance(w, tk.Text))
            use = next(w for w in editor_widgets if isinstance(w, ttk.Button)
                       and w.cget("text") == "Use recipe")
            field.delete("1.0", "end")
            field.insert("1.0", "-|-|65")
            use.invoke()
            self.assertTrue(editor.winfo_exists())
            field.delete("1.0", "end")
            field.insert("1.0", ".5,.5|-|5\n-|-|1")
            use.invoke()
            self.assertFalse(editor.winfo_exists())
            self.assertEqual(combos[2].get(), "Custom recipe")
            self.assertEqual(len(table.get_children()), 0)
            only.invoke()
            run.invoke()
            self.assertEqual(len(table.get_children()), 6)
            win.destroy()


if __name__ == "__main__":
    unittest.main()
