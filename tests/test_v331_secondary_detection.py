"""Independent detection settings, actual OpenCV masks and native dispatch."""
import json
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from anything_plays.secondary_detection import (
    validate_secondary_detection, secondary_detection, sample_detection,
)
from anything_plays.portable_profiles import make_bundle, parse_bundle, merge_portable_profile
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, normalize, default_for
from anything_plays.settings_defaults import DEFAULT
from anything_plays.libretro_input import IDS
from test_v33_camera_generation import CameraFrameBoundaryTests

OVERRIDE = {"tolerance": 8, "min_area": 200, "max_targets": 3}


class SecondaryDetectionTests(unittest.TestCase):
    def test_legacy_settings_inherit_current_values_not_snapshot(self):
        self.assertEqual(secondary_detection({}, 18, 55, 1), (18,55,1))
        self.assertEqual(secondary_detection({}, 30, 100, 16), (30,100,16))
        self.assertEqual(secondary_detection({"secondary_detection":OVERRIDE}, 18,55,1),
                         (8,200,3))

    def test_complete_strict_schema_and_bounds(self):
        for invalid in (None, [], {}, {"tolerance":8},
                        dict(OVERRIDE, min_area=True),
                        dict(OVERRIDE, tolerance=91),
                        dict(OVERRIDE, min_area=50001),
                        dict(OVERRIDE, max_targets=0),
                        dict(OVERRIDE, max_targets=17),
                        dict(OVERRIDE, max_targets="3"),
                        dict(OVERRIDE, camera_path="/private")):
            with self.assertRaises(ValueError):
                validate_secondary_detection(invalid)
            self.assertEqual(secondary_detection({"secondary_detection":invalid},18,55,1),
                             (18,55,1))
            profile = dict(default_for("gba",DEFAULT),secondary_detection=invalid)
            self.assertNotIn("secondary_detection",normalize("gba",profile,DEFAULT))
            with self.assertRaises(ValueError):
                make_bundle("gba",profile)

    def test_all_console_round_trips_and_legacy_restore(self):
        for system in BUTTONS_BY_SYSTEM:
            old = default_for(system,DEFAULT)
            enabled = dict(old,secondary_detection=dict(OVERRIDE),zone_image="/private/art")
            bundle = make_bundle(system,enabled)
            restored,_,_ = parse_bundle(json.dumps(bundle),selected_system=system)
            self.assertEqual(restored["secondary_detection"],OVERRIDE)
            self.assertNotIn("/private",json.dumps(bundle))
            self.assertNotIn("secondary_detection",normalize(system,old,DEFAULT))
            merged = merge_portable_profile(system,enabled,make_bundle(system,old)["profile"])
            self.assertNotIn("secondary_detection",merged)
            self.assertEqual(merged["zone_image"],"/private/art")

    def test_validation_returns_detached_configuration(self):
        source = dict(OVERRIDE)
        clean = validate_secondary_detection(source)
        clean["tolerance"] = 90
        self.assertEqual(source,OVERRIDE)

    def test_actual_sample_filters_small_secondary_without_changing_primary(self):
        frame = np.zeros((160,240,3),dtype=np.uint8)
        cv2.rectangle(frame,(10,10),(50,50),(0,0,255),-1)
        cv2.rectangle(frame,(90,10),(130,50),(255,0,0),-1)
        cv2.rectangle(frame,(175,15),(185,25),(255,0,0),-1)
        before = frame.copy()
        report = sample_detection(frame,[255,0,0],[0,0,255],(20,20,16),OVERRIDE)
        self.assertEqual(report["primary"],1)
        self.assertEqual(report["inherited_secondary"],2)
        self.assertEqual(report["candidate_secondary"],1)
        self.assertEqual(report["candidate_after_guard"],1)
        np.testing.assert_array_equal(frame,before)

    def test_actual_sample_applies_independent_target_cap(self):
        frame = np.zeros((120,240,3),dtype=np.uint8)
        for x in (10,90,170):
            cv2.rectangle(frame,(x,10),(x+35,45),(255,0,0),-1)
        report = sample_detection(frame,[255,0,0],[0,0,255],(20,20,1),
                                  dict(OVERRIDE,max_targets=2))
        self.assertEqual(report["inherited_secondary"],1)
        self.assertEqual(report["candidate_secondary"],2)

    def test_sample_guard_counts_and_invalid_frame_handling(self):
        frame = np.zeros((100,100,3),dtype=np.uint8)
        cv2.rectangle(frame,(15,15),(60,60),(0,0,255),-1)
        report = sample_detection(frame,[255,0,0],[255,0,0],(20,20,1),
                                  OVERRIDE,guard=True)
        self.assertEqual(report["suppressed"],2)
        self.assertEqual(report["candidate_after_guard"],0)
        for bad in (None,np.zeros((10,10)),np.zeros((0,0,3),dtype=np.uint8),
                    np.zeros((10,10,3),dtype=np.float32)):
            with self.assertRaises(ValueError):
                sample_detection(bad,[255,0,0],[255,0,0],(20,20,1),OVERRIDE)


def target(x,y):
    return ((x,y),np.array([[[x-5,y-5]],[[x+5,y-5]],[[x+5,y+5]],[[x-5,y+5]]],dtype=np.int32))


class SecondaryDetectionDispatchTests(unittest.TestCase):
    def test_live_detection_uses_distinct_limits_and_one_hsv_snapshot(self):
        app = CameraFrameBoundaryTests.build_scene("Held while visible")
        app.cfg["secondary_detection"] = dict(OVERRIDE)
        with patch("anything_plays.ui_camera.locate_targets",
                   side_effect=([target(45,60)],[target(145,60)])) as locate:
            app.draw_camera()
        first,second = locate.call_args_list
        self.assertEqual(first.args[2:4],(18,55))
        self.assertEqual(second.args[2:4],(8,200))
        self.assertEqual(first.kwargs["max_targets"],1)
        self.assertEqual(second.kwargs["max_targets"],3)
        self.assertIs(first.kwargs["hsv"],second.kwargs["hsv"])
        app.emu.inputs.before_frame(True)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)

    def test_disabled_secondary_skips_detection_even_with_override(self):
        app = CameraFrameBoundaryTests.build_scene("Held while visible")
        app.cfg["secondary_detection"] = dict(OVERRIDE)
        app.color2_enabled.set(False)
        with patch("anything_plays.ui_camera.locate_targets",return_value=[]) as locate:
            app.draw_camera()
        locate.assert_called_once()

    def test_tuning_change_revokes_pending_press_confirmation(self):
        app = CameraFrameBoundaryTests.build_scene("Held while visible")
        app.cfg["press_confirmation_frames"] = 2
        def draw():
            with patch("anything_plays.ui_camera.locate_targets",
                       side_effect=([target(45,60)],[target(145,60)])):
                app.draw_camera()
            app.emu.inputs.before_frame(True)
        draw()
        app.cfg["secondary_detection"] = dict(OVERRIDE)
        draw()
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),0)
        draw()
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)


if __name__ == "__main__":
    unittest.main()
