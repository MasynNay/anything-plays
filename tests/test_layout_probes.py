"""Layout probes must use identical, bounded, verified positions."""
import copy
import os
import unittest
from unittest.mock import patch

from anything_plays.control_playground import ControlPlayground
from anything_plays.layout_probes import PROBE_RECIPES, plan_probes, PROBES_PER_PAGE
from anything_plays.profile_comparison import compare_profiles
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import default_for, DISABLED_MAPPING


def model(**changes):
    profile = default_for("gba", DEFAULT)
    profile["zones"] = {"A": [.01,.01,.04,.04], "B": [.8,.8,.9,.9]}
    profile["mapping"] = {"A": "A", "B": "B"}
    profile["shuffle_enabled"] = False
    profile.update(changes)
    return ControlPlayground("gba", profile)


class LayoutProbeTests(unittest.TestCase):
    def test_tiny_zone_covered_by_adaptive_probe(self):
        a = model(press_confirmation_frames=5)
        result = compare_profiles(a, a, PROBE_RECIPES[0])
        self.assertEqual(result.different_steps, 0)
        self.assertEqual(result.probe_plan.pages, 1)
        self.assertEqual(len(result.probe_plan.points), 2)
        observed = {action for row in result.rows for action in row.left.confirmed[0]}
        self.assertEqual(observed, {"A", "B"})
        for row in result.rows:
            if row.phase == "Release":
                self.assertEqual(row.left.confirmed, ((), ()))

    def test_both_layouts_contribute_and_order_is_symmetric(self):
        a = model()
        b = model(zones={"A": [.2,.2,.3,.3], "B": [.4,.4,.5,.5]})
        ab, ba = plan_probes(a,b,0), plan_probes(b,a,0)
        self.assertEqual(ab.points, ba.points)
        self.assertEqual(len(ab.points), 4)
        result = compare_profiles(a,b,PROBE_RECIPES[0])
        self.assertGreater(result.different_steps, 0)

    def test_reports_shadowed_and_subpixel_zones(self):
        a = model(zones={"A":[.1,.1,.4,.4], "B":[.2,.2,.3,.3]})
        b = model(zones={"A":[.5001,.5001,.5002,.5002], "B":[.6,.6,.7,.7]})
        plan = plan_probes(a,b,0)
        self.assertEqual(plan.missing, ("A: B", "B: A"))
        self.assertEqual(len(plan.points),2)

    def test_disabled_zones_not_intentionally_sampled(self):
        a = model(mapping={"A":DISABLED_MAPPING, "B":"B"})
        plan = plan_probes(a,a,0)
        self.assertEqual(len(plan.points),1)
        self.assertEqual(plan.missing,())

    def test_secondary_unavailable_and_unsupported(self):
        a = model()
        b = model(color2_enabled=True, color2_player="Player 2")
        plan = plan_probes(a,b,1)
        self.assertEqual(plan.points,())
        self.assertEqual(plan.blocked,("A: secondary disabled","B: player port unsupported"))
        result = compare_profiles(a,b,PROBE_RECIPES[1])
        self.assertEqual(len(result.rows),1)
        self.assertEqual(result.rows[0].positions,(None,None))

    def test_secondary_geometry_and_mapping(self):
        profile = default_for("gba", DEFAULT)
        a = model(color2_enabled=True,color2_player="Player 1",
                  zones2= {k: profile["zones"][k] for k in profile["mapping"]},
                  mapping2={k: ("A" if k == "A" else DISABLED_MAPPING)
                            for k in profile["mapping"]})
        result = compare_profiles(a,a,PROBE_RECIPES[1])
        self.assertEqual(len(result.probe_plan.points),1)
        self.assertTrue(any(row.left.confirmed[0] == ("A",) for row in result.rows))
        self.assertTrue(all(row.positions[0] is None for row in result.rows))

    def test_paging_no_dropped_points_and_strict_bound(self):
        # Disjoint, console-valid zone grids for both profiles.
        profile = default_for("gba", DEFAULT)
        names = list(profile["mapping"])
        a = model(zones={n:[i*.08,.1,i*.08+.04,.2] for i,n in enumerate(names)},
                  mapping=profile["mapping"])
        b = model(zones={n:[i*.08,.5,i*.08+.04,.6] for i,n in enumerate(names)},
                  mapping=profile["mapping"])
        plan = plan_probes(a,b,0)
        self.assertEqual(len(plan.points),2*len(names))
        self.assertGreater(plan.pages,1)
        observed=[]
        for page in range(1,plan.pages+1):
            rows=plan.sequence(page)
            self.assertLessEqual(len(rows),64)
            observed.extend(positions[0] for phase,positions in rows[1::6])
        self.assertEqual(tuple(observed),plan.points)
        for page in (0,plan.pages+1,True):
            with self.assertRaises(ValueError):
                plan.sequence(page)

    def test_no_mutation_of_input_models(self):
        a,b=model(),model()
        before=copy.deepcopy((a.profile,b.profile))
        with patch.object(a,"step",side_effect=AssertionError("advanced source")), \
                patch.object(b,"step",side_effect=AssertionError("advanced source")):
            compare_profiles(a,b,PROBE_RECIPES[0])
        self.assertEqual((a.profile,b.profile),before)


class ProbeTkTests(unittest.TestCase):
    def test_actual_comparison_selects_probe_page_and_retires_stale_replay(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        from anything_plays.ui_profile_comparison import show_profile_comparison
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        a = model()
        app = SimpleNamespace(preferences_path="preferences.json", THEMES={},
                              system_key=SimpleNamespace(get=lambda:"gba"), _closing=False)
        with patch("anything_plays.ui_profile_comparison.snapshot_playground",return_value=a), \
                patch("anything_plays.ui_profile_comparison.NamedPresetStore") as store:
            store.return_value.list.return_value = ()
            win = show_profile_comparison(app, root)
            def descendants(w):
                for child in w.winfo_children():
                    yield child
                    yield from descendants(child)
            widgets=list(descendants(win))
            combos=[w for w in widgets if isinstance(w,ttk.Combobox)]
            table=next(w for w in widgets if isinstance(w,ttk.Treeview))
            spin=next(w for w in widgets if isinstance(w,ttk.Spinbox))
            buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
            self.assertTrue(spin.instate(["disabled"]))
            combos[2].set(PROBE_RECIPES[0])
            self.assertFalse(spin.instate(["disabled"]))
            buttons["Run comparison"].invoke()
            self.assertEqual(len(table.get_children()),13)
            buttons["Replay"].invoke()
            replay=win._trajectory_replay
            self.assertTrue(replay.winfo_exists())
            spin.set("2")
            self.assertFalse(replay.winfo_exists())
            self.assertEqual(len(table.get_children()),0)
            buttons["Run comparison"].invoke()
            self.assertTrue(buttons["Replay"].instate(["disabled"]))
            combos[2].set(PROBE_RECIPES[1])
            self.assertEqual(spin.get(),"1")
            buttons["Run comparison"].invoke()
            self.assertEqual(len(table.get_children()),1)
            win.destroy()


if __name__ == "__main__":
    unittest.main()
