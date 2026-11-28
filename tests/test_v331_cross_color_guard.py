"""Opt-in ambiguous cross-color suppression, without camera devices."""
import json
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from anything_plays.tracking import locate_targets, suppress_cross_color_overlap
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, default_for, normalize
from anything_plays.settings_defaults import DEFAULT
from anything_plays.portable_profiles import make_bundle, parse_bundle, merge_portable_profile
from anything_plays.libretro_input import IDS
from test_v33_camera_generation import CameraFrameBoundaryTests


def target(x,y,w=20,h=20):
    return ((x+w//2,y+h//2),np.array([[[x,y]],[[x+w,y]],[[x+w,y+h]],[[x,y+h]]],dtype=np.int32))


class OverlapGeometryTests(unittest.TestCase):
    def test_identical_and_nearly_identical_detections_suppressed(self):
        for offset in (0,2,4):
            a,b,count = suppress_cross_color_overlap([target(10,10)],[target(10+offset,10)])
            self.assertEqual((a,b,count),([],[],2))

    def test_distinct_and_edge_touching_targets_remain(self):
        a,b = target(10,10),target(30,10)
        one,two,count = suppress_cross_color_overlap([a],[b])
        self.assertIs(one[0],a)
        self.assertIs(two[0],b)
        self.assertEqual(count,0)

    def test_unambiguous_matches_preserve_order_and_original_arrays(self):
        shared, left, right = target(50,50),target(2,2),target(100,100)
        before = shared[1].copy()
        a,b,count = suppress_cross_color_overlap([left,shared],[shared,right])
        self.assertEqual(count,2)
        self.assertIs(a[0],left)
        self.assertIs(b[0],right)
        np.testing.assert_array_equal(shared[1],before)

    def test_real_opencv_same_color_component_matches_both_masks(self):
        frame = np.zeros((120,180,3),dtype=np.uint8)
        cv2.rectangle(frame,(15,20),(65,75),(0,0,255),-1)
        a = locate_targets(frame,[255,0,0],20,30)
        b = locate_targets(frame,[255,20,0],20,30)
        self.assertEqual((len(a),len(b)),(1,1))
        self.assertEqual(suppress_cross_color_overlap(a,b),([],[],2))

    def test_empty_color_keeps_other_matches(self):
        a = target(10,10)
        one,two,count = suppress_cross_color_overlap([a],[])
        self.assertIs(one[0],a)
        self.assertEqual((two,count),([],0))

    def test_opt_in_round_trip_and_legacy_defaults_all_consoles(self):
        for system in BUTTONS_BY_SYSTEM:
            old = default_for(system,DEFAULT)
            self.assertNotIn("cross_color_guard",normalize(system,old,DEFAULT))
            enabled = dict(old,cross_color_guard=True)
            bundle = make_bundle(system,enabled)
            result,_,_ = parse_bundle(json.dumps(bundle),selected_system=system)
            self.assertIs(result["cross_color_guard"],True)
            self.assertNotIn("cross_color_guard",merge_portable_profile(system,enabled,
                make_bundle(system,old)["profile"]))
            for invalid in (1,"yes",[],None):
                self.assertNotIn("cross_color_guard",normalize(system,dict(old,cross_color_guard=invalid),DEFAULT))
                with self.assertRaises(ValueError):
                    make_bundle(system,dict(old,cross_color_guard=invalid))


class OverlapDispatchTests(unittest.TestCase):
    def build(self,mode,enabled=True):
        app = CameraFrameBoundaryTests.build_scene(mode)
        app.cfg["cross_color_guard"] = enabled
        return app

    def draw(self,app,a,b):
        with patch("anything_plays.ui_camera.locate_targets",side_effect=(a,b)):
            app.draw_camera()
        app.emu.inputs.before_frame(True)

    def test_guard_prevents_double_input_in_held_and_pulse_modes(self):
        for mode in ("Held while visible","Pulse (classic)"):
            app = self.build(mode)
            a = target(30,40)
            self.draw(app,[a],[a])
            inputs = app.emu.inputs
            self.assertEqual(inputs.state(0,1,0,IDS["A"]),0)
            self.assertEqual(inputs.state(1,1,0,IDS["A"]),0)
            self.assertTrue(inputs.commands.empty())
            self.assertIn("2 ambiguous detections suppressed",app.action.get())

    def test_legacy_tracking_remains_unchanged_when_disabled(self):
        app = self.build("Held while visible",False)
        a = target(30,40)
        self.draw(app,[a],[a])
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["A"]),1)

    def test_ambiguity_releases_held_inputs_then_independent_targets_recover(self):
        app = self.build("Held while visible")
        left,right = target(30,40),target(130,40)
        self.draw(app,[left],[right])
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)
        self.draw(app,[left],[left])
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),0)
        self.draw(app,[left],[right])
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)


if __name__ == "__main__":
    unittest.main()
