"""Bounded sample tuning sweep: actual contours, exact detector parity and UI."""
import os
from collections import deque
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import tkinter as tk
from tkinter import ttk

import cv2
import numpy as np
from anything_plays.calibration_sample_lab import (
    sample_candidates, evaluate_sample, suggest_sample, MAX_SAMPLE_PIXELS,
)
from anything_plays.tracking import locate_targets
from anything_plays.ui_calibration import CalibrationMixin
from anything_plays.ui_calibration_sample_lab import show_calibration_sample_lab


def frame_fixture():
    frame = np.zeros((120,200,3), dtype=np.uint8)
    cv2.rectangle(frame,(12,20),(62,70),(0,0,255),-1)
    cv2.rectangle(frame,(120,20),(132,32),(0,0,255),-1)
    return frame


class SampleLabTests(unittest.TestCase):
    def test_candidates_include_current_and_are_bounded(self):
        for tolerance,area in ((1,5),(90,50000),(20,120)):
            rows = sample_candidates(tolerance,area)
            self.assertIn((tolerance,area),rows)
            self.assertLessEqual(len(rows),24)
            self.assertEqual(len(rows),len(set(rows)))
            self.assertTrue(all(1<=t<=90 and 5<=a<=50000 for t,a in rows))

    def test_suggestion_rejects_small_distractor_without_losing_target(self):
        frame = frame_fixture()
        before = frame.copy()
        rows = evaluate_sample(frame,[255,0,0],(35,45),20,120,1)
        suggestion = suggest_sample(rows,20,120)
        self.assertTrue(suggestion.target_hit)
        self.assertEqual(suggestion.other_matches,0)
        self.assertEqual(suggestion.tolerance,20)
        self.assertEqual(suggestion.min_area,240)
        np.testing.assert_array_equal(frame,before)

    def test_candidate_results_match_exact_live_detector(self):
        frame = frame_fixture()
        for cap in (1,16):
            for row in evaluate_sample(frame,[255,0,0],(35,45),20,120,cap):
                expected = locate_targets(frame,[255,0,0],row.tolerance,row.min_area,
                                          max_targets=cap)
                self.assertEqual(row.visible_matches,len(expected))
                self.assertEqual(row.target_hit,any(
                    cv2.pointPolygonTest(contour,(35.,45.),False)>=0
                    for _,contour in expected))

    def test_no_marked_hit_means_no_suggestion(self):
        rows = evaluate_sample(frame_fixture(),[255,0,0],(190,100),20,120,1)
        self.assertIsNone(suggest_sample(rows,20,120))

    def test_primary_single_target_limit_does_not_claim_small_object_hit(self):
        rows = evaluate_sample(frame_fixture(),[255,0,0],(125,25),20,120,1)
        self.assertIsNone(suggest_sample(rows,20,120))
        rows = evaluate_sample(frame_fixture(),[255,0,0],(125,25),20,120,16)
        self.assertIsNotNone(suggest_sample(rows,20,120))

    def test_reuses_one_hsv_and_at_most_six_detector_passes(self):
        with patch("anything_plays.tracking.locate_targets", wraps=locate_targets) as locate:
            rows = evaluate_sample(frame_fixture(),[255,0,0],(35,45),20,120,1)
        self.assertLessEqual(locate.call_count,6)
        self.assertLessEqual(len(rows),24)
        hsv = locate.call_args_list[0].kwargs["hsv"]
        self.assertTrue(all(call.kwargs["hsv"] is hsv for call in locate.call_args_list))

    def test_invalid_sample_and_values_rejected(self):
        for frame in (None,np.zeros((10,10)),np.zeros((0,0,3),np.uint8),
                      np.zeros((1081,1920,3),np.uint8)):
            with self.assertRaises(ValueError):
                evaluate_sample(frame,[255,0,0],(1,1),20,120,1)
        for point in ((-1,0),(200,0),(float("nan"),0),None):
            with self.assertRaises(ValueError):
                evaluate_sample(frame_fixture(),[255,0,0],point,20,120,1)
        for tolerance,area,cap in ((0,120,1),(20,4,1),(20,120,17),(True,120,1)):
            with self.assertRaises(ValueError):
                evaluate_sample(frame_fixture(),[255,0,0],(35,45),tolerance,area,cap)


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


@unittest.skipUnless(os.environ.get("DISPLAY"),"Actual Tk requires a display")
class SampleLabUITests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.geometry("400x250")
        parent = tk.Toplevel(self.root)
        self.app = SimpleNamespace(root=self.root,_calibration_window=parent,
            _calibration_sampled=True,cap=object(),frame=frame_fixture(),
            cfg={"rgb":[255,0,0]},tolerance=tk.IntVar(self.root,20),
            min_area=tk.IntVar(self.root,120),multi_fish_enabled=tk.BooleanVar(self.root,False),
            system_key=tk.StringVar(self.root,"gba"),stop_controls=Mock(),
            _calibration_history=deque([(1,2)]),_calibration_reset_stability=Mock(),
            _calibration_diagnostics=tk.StringVar(self.root,""))
        self.window = show_calibration_sample_lab(self.app)
        self.root.update()
        self.assertTrue(self.window.winfo_viewable())
        self.canvas = next(w for w in descendants(self.window) if isinstance(w,tk.Canvas))
        self.table = next(w for w in descendants(self.window) if isinstance(w,ttk.Treeview))

    def button(self,name):
        return next(w for w in descendants(self.window)
                    if isinstance(w,ttk.Button) and w.cget("text")==name)

    def analyze(self):
        self.canvas.event_generate("<Button-1>",x=35,y=45)
        self.button("Analyze sample").invoke()
        self.assertTrue(self.table.selection())

    def test_sample_analysis_cancel_and_confirmed_stage(self):
        before = self.app.frame.copy()
        self.analyze()
        self.app.stop_controls.assert_not_called()
        self.assertEqual(self.app.min_area.get(),120)
        with patch("anything_plays.ui_calibration_sample_lab.messagebox.askyesno",return_value=False):
            self.button("Stage selected").invoke()
        self.assertEqual(self.app.min_area.get(),120)
        with patch("anything_plays.ui_calibration_sample_lab.messagebox.askyesno",return_value=True):
            self.button("Stage selected").invoke()
        self.assertEqual(self.app.min_area.get(),240)
        self.app.stop_controls.assert_called_once()
        self.assertEqual(len(self.app._calibration_history),0)
        np.testing.assert_array_equal(self.app.frame,before)

    def test_stale_camera_or_changed_tuning_never_stages(self):
        self.analyze()
        self.app.cap = object()
        self.button("Stage selected").invoke()
        self.assertEqual(self.app.min_area.get(),120)
        self.app.stop_controls.assert_not_called()
        CalibrationMixin._calibration_discard_sample_lab(self.app)
        self.assertFalse(self.window.winfo_exists())


if __name__ == "__main__":
    unittest.main()
