"""Configuration advice remains evidence-based and read-only."""
import copy
import os
import unittest
from unittest.mock import patch

from anything_plays.control_playground import ControlPlayground
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import default_for, DISABLED_MAPPING
from anything_plays.tracking_recommendations import review_configuration


def model(**changes):
    profile=default_for("gba",DEFAULT)
    profile.update(zones={"A":[.1,.1,.4,.4],"B":[.5,.5,.8,.8]},
                   mapping={"A":"A","B":"B"},shuffle_enabled=False,
                   press_confirmation_frames=3,color2_enabled=False)
    profile.update(changes)
    return ControlPlayground("gba",profile)


class RecommendationTests(unittest.TestCase):
    def test_hidden_zone_and_sampling_evidence(self):
        a=model(zones={"A":[.1,.1,.5,.5],"B":[.2,.2,.3,.3]})
        review=review_configuration(a)
        hidden=[f for f in review.findings if f.category=="Hidden zone"]
        self.assertEqual(len(hidden),1)
        self.assertEqual(hidden[0].scope,"Color 1 · B")
        self.assertIn("Zero positive-area",hidden[0].evidence)
        self.assertTrue(any(f.category=="Sampling limit" for f in review.findings))

    def test_partial_overlap_and_shared_border(self):
        a=model(zones={"A":[.1,.1,.4,.4],"B":[.3,.1,.6,.4]})
        self.assertTrue(any(f.category=="Partial overlap" for f in review_configuration(a).findings))
        b=model(zones={"A":[.1,.1,.4,.4],"B":[.4,.1,.7,.4]})
        self.assertFalse(any(f.category in ("Hidden zone","Partial overlap")
                             for f in review_configuration(b).findings))

    def test_disabled_zone_is_not_a_conflict(self):
        a=model(zones={"A":[.1,.1,.5,.5],"B":[.2,.2,.3,.3]},
                mapping={"A":"A","B":DISABLED_MAPPING})
        self.assertFalse(any(f.category in ("Hidden zone","Partial overlap","Sampling limit")
                             for f in review_configuration(a).findings))

    def test_unavailable_secondary_player_is_explicit(self):
        a=model(color2_enabled=True,color2_player="Player 2")
        findings=review_configuration(a).findings
        self.assertTrue(any(f.category=="Routing" and f.scope=="Color 2" for f in findings))
        self.assertFalse(any(f.scope=="Player 2" and f.category=="Optional action coverage"
                             for f in findings))

    def test_shared_player_coverage_unions_colors(self):
        a=model(mapping={"A":"A","B":DISABLED_MAPPING},color2_enabled=True,
                color2_player="Player 1",mapping2={"A":"B","B":DISABLED_MAPPING})
        coverage=next(f for f in review_configuration(a).findings
                      if f.category=="Optional action coverage")
        self.assertEqual(coverage.scope,"Player 1")
        missing=coverage.evidence.split(": ",1)[1].rstrip(".").split(", ")
        self.assertNotIn("A",missing)
        self.assertNotIn("B",missing)

    def test_preview_same_targets_and_no_live_mutation(self):
        a=model()
        before=copy.deepcopy(a.profile)
        with patch.object(a,"step",side_effect=AssertionError("live model advanced")):
            review=review_configuration(a)
        self.assertEqual(a.profile,before)
        self.assertEqual(review.current_frames,3)
        self.assertEqual([p.frames for p in review.confirmation],[1,2,3,4,5])
        self.assertEqual([p.brief_candidates for p in review.confirmation],[1]*5)
        self.assertEqual([p.brief_confirmed for p in review.confirmation],[1,0,0,0,0])
        self.assertEqual([p.sustained_candidates for p in review.confirmation],[6]*5)
        self.assertEqual([p.sustained_confirmed for p in review.confirmation],[6,5,4,3,2])
        self.assertTrue(all(p.release_violations==0 for p in review.confirmation))

    def test_no_usable_primary_is_not_a_recommendation_to_apply(self):
        a=model(mapping={"A":DISABLED_MAPPING,"B":DISABLED_MAPPING})
        review=review_configuration(a)
        self.assertEqual(review.confirmation,())
        self.assertTrue(any(f.category=="Preview unavailable" for f in review.findings))


class RecommendationTkTests(unittest.TestCase):
    def test_review_selection_preview_and_read_only_tool_links(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        from anything_plays.ui_tracking_studio import launch_tool
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK")=="1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors=[]
        root.report_callback_exception=lambda *args:errors.append(args)
        a=model()
        app=SimpleNamespace(_closing=False)
        with patch("anything_plays.ui_tracking_studio.snapshot_playground",return_value=a), \
                patch("anything_plays.ui_layout_audit.show_layout_audit") as layout, \
                patch("anything_plays.ui_scenario_lab.show_scenario_lab") as scenario:
            win=launch_tool(app,root,"recommendations")
            def descendants(w):
                for child in w.winfo_children():
                    yield child
                    yield from descendants(child)
            widgets=list(descendants(win))
            tables=[w for w in widgets if isinstance(w,ttk.Treeview)]
            self.assertEqual(len(tables),2)
            self.assertEqual(len(tables[1].get_children()),5)
            tables[0].selection_set(tables[0].get_children()[0])
            tables[0].event_generate("<<TreeviewSelect>>")
            root.update()
            buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
            self.assertEqual(set(buttons),{"Layout inspector","Scenario lab","Close"})
            buttons["Layout inspector"].invoke()
            buttons["Scenario lab"].invoke()
            layout.assert_called_once_with(win,a)
            scenario.assert_called_once_with(win,a)
            self.assertEqual(errors,[])
            buttons["Close"].invoke()


if __name__=="__main__":
    unittest.main()
