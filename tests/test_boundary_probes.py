"""Paired boundary stress probes use the actual discrete hit rule."""
import os
import unittest
from unittest.mock import patch

from anything_plays.boundary_probes import BOUNDARY_RECIPES, MAX_PAIRS, plan_boundaries
from anything_plays.control_playground import ControlPlayground
from anything_plays.profile_comparison import compare_profiles, compare_probe_pages
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import default_for, DISABLED_MAPPING
from anything_plays.tracking_diagnostic_report import build_report


def model(**changes):
    profile = default_for("gba", DEFAULT)
    profile.update(zones={"A":[.1,.1,.4,.4],"B":[.4,.1,.7,.4]},
                   mapping={"A":"A","B":"B"}, shuffle_enabled=False,
                   press_confirmation_frames=5)
    profile.update(changes)
    return ControlPlayground("gba",profile)


class BoundaryTests(unittest.TestCase):
    def test_shared_edge_respects_inclusive_precedence(self):
        a=model()
        plan=plan_boundaries(a,a,0)
        pixels=[tuple(tuple(int(v*1000) for v in p) for p in pair) for pair in plan.points]
        self.assertIn(((400,250),(401,250)),pixels)
        self.assertNotIn(((399,250),(400,250)),pixels)
        for p,q in pixels:
            self.assertEqual(sum(abs(x-y) for x,y in zip(p,q)),1)

    def test_deterministic_union_and_page_bound(self):
        a=model()
        b=model(zones={"A":[.15,.5,.35,.7],"B":[.45,.5,.65,.7]})
        plan=plan_boundaries(a,b,0)
        self.assertEqual(plan.points,plan_boundaries(b,a,0).points)
        self.assertGreater(plan.pages,1)
        pairs=[]
        for page in range(1,plan.pages+1):
            rows=plan.sequence(page)
            self.assertLessEqual(len(rows),64)
            for i in range(1,len(rows),11):
                pairs.append((rows[i][1][0],rows[i+5][1][0]))
                self.assertEqual(rows[i+10][1],(None,None))
        self.assertEqual(tuple(pairs),plan.points)
        with self.assertRaises(ValueError):
            plan.sequence(plan.pages+1)

    def test_disabled_and_frame_edges_not_fabricated(self):
        a=model(zones={"A":[0,0,.2,.2],"B":[.5,.5,.7,.7]},
                mapping={"A":"A","B":DISABLED_MAPPING})
        plan=plan_boundaries(a,a,0)
        self.assertEqual(len(plan.points),2)
        self.assertIn("A: A left",plan.missing)
        self.assertIn("A: A top",plan.missing)
        self.assertFalse(any(" B " in label for label in plan.missing))

    def test_budget_is_bounded_and_disclosed(self):
        profile=default_for("gba",DEFAULT)
        names=list(profile["mapping"])
        a=model(zones={n:[i*.08,.1,i*.08+.04,.2] for i,n in enumerate(names)},
                mapping=profile["mapping"])
        b=model(zones={n:[i*.08,.5,i*.08+.04,.6] for i,n in enumerate(names)},
                mapping=profile["mapping"])
        plan=plan_boundaries(a,b,0)
        self.assertEqual(len(plan.points),MAX_PAIRS)
        self.assertGreater(plan.omitted,0)
        self.assertEqual(plan.pages,8)

    def test_report_counts_settled_crossings_and_preserves_models(self):
        a,b=model(),model()
        with patch.object(a,"step",side_effect=AssertionError("live")), \
                patch.object(b,"step",side_effect=AssertionError("live")):
            pages=compare_probe_pages(a,b,0,boundary=True)
        report=build_report(pages,"gba")
        probe=report["probe"]
        self.assertEqual(probe["kind"],"boundary")
        self.assertEqual(probe["sampled_positions"],len(pages[0].probe_plan.points))
        self.assertEqual(probe["confirmed_crossings"],[probe["sampled_positions"]]*2)
        self.assertEqual(report["different_observations"],0)
        self.assertEqual(pages[0],compare_profiles(a,b,BOUNDARY_RECIPES[0]))

    def test_secondary_unavailable(self):
        a=model()
        b=model(color2_enabled=True,color2_player="Player 2")
        plan=plan_boundaries(a,b,1)
        self.assertEqual(plan.points,())
        self.assertEqual(plan.blocked,("A: secondary disabled","B: player port unsupported"))
        self.assertEqual(len(compare_profiles(a,b,BOUNDARY_RECIPES[1]).rows),1)


class BoundaryTkTests(unittest.TestCase):
    def test_boundary_comparison_and_all_pages_report(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        from anything_plays.ui_profile_comparison import show_profile_comparison
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK")=="1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors=[]
        root.report_callback_exception=lambda *args:errors.append(args)
        app=SimpleNamespace(preferences_path="preferences.json",THEMES={},
                            system_key=SimpleNamespace(get=lambda:"gba"),_closing=False)
        with patch("anything_plays.ui_profile_comparison.snapshot_playground",return_value=model()), \
                patch("anything_plays.ui_profile_comparison.NamedPresetStore") as store:
            store.return_value.list.return_value=()
            win=show_profile_comparison(app,root)
            def descendants(w):
                for child in w.winfo_children():
                    yield child
                    yield from descendants(child)
            widgets=list(descendants(win))
            combos=[w for w in widgets if isinstance(w,ttk.Combobox)]
            buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
            combos[2].set(BOUNDARY_RECIPES[0])
            buttons["Run comparison"].invoke()
            self.assertFalse(buttons["Replay"].instate(["disabled"]))
            buttons["All pages report"].invoke()
            report=win._tracking_report
            self.assertTrue(report.winfo_exists())
            labels=[w.cget("text") for w in descendants(report) if isinstance(w,ttk.Label)]
            self.assertTrue(any("crossings sampled" in text and "Confirmed action changes" in text for text in labels))
            combos[2].set("Grid sweep")
            self.assertFalse(report.winfo_exists())
            self.assertEqual(errors,[])
            win.destroy()


if __name__=="__main__":
    unittest.main()
