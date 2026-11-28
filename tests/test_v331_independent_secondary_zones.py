"""Independent secondary geometry: persistence, rendering and native routing."""
import copy
import json
import unittest
from unittest.mock import patch

import numpy as np

from anything_plays.accessible_layouts import build_layout, layout_changes
from anything_plays.portable_profiles import make_bundle, parse_bundle, merge_portable_profile
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, default_for, normalize, fit_to_grid, DISABLED_MAPPING
from anything_plays.libretro_input import IDS
from anything_plays.ui_named_presets import layout_preview
from anything_plays.ui_secondary_zones import drag_rectangle
from anything_plays.zone_rendering import render_secondary_geometry
from test_v33_camera_generation import CameraFrameBoundaryTests


class SecondaryGeometryTests(unittest.TestCase):
    def test_all_console_profiles_round_trip_independent_geometry(self):
        for system, buttons in BUTTONS_BY_SYSTEM.items():
            original = default_for(system, DEFAULT)
            original["zones2"] = {name: copy.deepcopy(original["zones"][name]) for name in buttons}
            original["zones2"]["A"] = [.2,.3,.5,.7]
            original["zone_image"] = "/private/art.png"
            bundle = make_bundle(system, original)
            restored, _, _ = parse_bundle(json.dumps(bundle), selected_system=system)
            self.assertEqual(normalize(system, restored, DEFAULT)["zones2"], original["zones2"])
            self.assertNotIn("/private", json.dumps(bundle))
            merged = merge_portable_profile(system, original,
                make_bundle(system, default_for(system, DEFAULT))["profile"])
            self.assertNotIn("zones2", merged)
            self.assertEqual(merged["zone_image"], original["zone_image"])

    def test_invalid_geometry_rejected_without_partial_layout(self):
        original = default_for("gba", DEFAULT)
        complete = {name: original["zones"][name] for name in BUTTONS_BY_SYSTEM["gba"]}
        for invalid in ({}, {"A":[0,0,1,1]}, dict(complete, Shuffle=[0,0,1,1]),
                        dict(complete, A=[0,0,2,1]), dict(complete, A=[0,0,0,1]),
                        dict(complete, A=[False,0,1,1])):
            profile = dict(original, zones2=invalid)
            self.assertNotIn("zones2", normalize("gba", profile, DEFAULT))
            with self.assertRaises(ValueError):
                make_bundle("gba", profile)

    def test_primary_grid_and_builtin_starters_do_not_mutate_secondary_geometry(self):
        profile = default_for("gba", DEFAULT)
        profile["color2_enabled"] = True
        profile["zones2"] = {name: copy.deepcopy(profile["zones"][name])
                             for name in BUTTONS_BY_SYSTEM["gba"]}
        profile["zones2"]["A"] = [.2,.3,.5,.7]
        original = copy.deepcopy(profile["zones2"])
        fit_to_grid(profile, "gba")
        self.assertEqual(profile["zones2"], original)
        starter = build_layout("gba", "actions", profile)["profile"]
        self.assertNotIn("zones2", starter)
        self.assertEqual(profile["zones2"], original)
        self.assertTrue(layout_changes("gba", profile, starter)["secondary_geometry_changed"])

    def test_drag_rectangle_handles_reverse_and_outside_drags(self):
        self.assertEqual(drag_rectangle((80,70),(20,10),100,100), [.2,.1,.8,.7])
        self.assertEqual(drag_rectangle((-10,-10),(110,110),100,100), [0,0,1,1])
        self.assertIsNone(drag_rectangle((1,1),(2,2),100,100))
        self.assertIsNone(drag_rectangle((1,1),(20,20),0,100))

    def test_preview_exposes_separate_secondary_geometry_only_when_enabled(self):
        profile = default_for("gba", DEFAULT)
        profile["zones2"] = {name: copy.deepcopy(profile["zones"][name])
                             for name in BUTTONS_BY_SYSTEM["gba"]}
        profile["zones2"]["A"] = [.2,.3,.5,.7]
        self.assertNotIn("2:A", {row[0] for row in layout_preview("gba", profile)})
        profile["color2_enabled"] = True
        rows = {name: (action, rect) for name,action,rect in layout_preview("gba", profile)}
        self.assertEqual(rows["2:A"], ("A", (.2,.3,.5,.7)))
        self.assertEqual(rows["A"][1], tuple(profile["zones"]["A"]))

    def test_secondary_render_is_nonmutating_and_disabled_zone_not_drawn(self):
        frame = np.zeros((100,100,3), dtype=np.uint8)
        result = render_secondary_geometry(frame,
            {"A":[.1,.1,.4,.4],"B":[.6,.6,.9,.9]},
            {"A":"A","B":DISABLED_MAPPING}, {"A"})
        self.assertFalse(frame.any())
        self.assertTrue(result[10:41,10:41].any())
        self.assertFalse(result[60:91,60:91].any())


class SecondaryGeometryRoutingTests(unittest.TestCase):
    def draw(self, app, mode, secondary=True):
        contour = np.array([[[1,1]],[[2,1]],[[2,2]]], dtype=np.int32)
        primary = [((45,60),contour)]
        second = [((45,60),contour)] if secondary else []
        with patch("anything_plays.ui_camera.locate_targets", side_effect=(primary,second)):
            app.draw_camera()
        app.emu.inputs.before_frame(True)

    def build(self, mode):
        app = CameraFrameBoundaryTests.build_scene(mode)
        app.cfg["zones2"] = {"PrimaryZone":[.5,0,1,1],"SecondaryZone":[0,0,.5,1]}
        return app

    def test_same_coordinate_activates_different_geometric_zones(self):
        for mode in ("Held while visible","Pulse (classic)"):
            app = self.build(mode)
            self.draw(app, mode)
            inputs = app.emu.inputs
            self.assertEqual(inputs.state(0,1,0,IDS["A"]),1)
            self.assertEqual(inputs.state(1,1,0,IDS["B"]),1)
            self.assertEqual(inputs.state(1,1,0,IDS["A"]),0)

    def test_secondary_target_loss_releases_only_its_input(self):
        app = self.build("Held while visible")
        self.draw(app, "Held while visible")
        self.draw(app, "Held while visible", secondary=False)
        inputs = app.emu.inputs
        self.assertEqual(inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(inputs.state(1,1,0,IDS["B"]),0)

    def test_separate_geometry_never_activates_primary_shuffle(self):
        from unittest.mock import Mock
        app = self.build("Held while visible")
        app.shuffle_enabled.set(True)
        app.cfg["zones"]["Shuffle"] = [0,0,.5,1]
        # Primary target absent; secondary hits its independent B zone.
        contour = np.array([[[1,1]],[[2,1]],[[2,2]]], dtype=np.int32)
        app.shuffle_zones = Mock()
        with patch("anything_plays.ui_camera.locate_targets",
                   side_effect=([], [((45,60),contour)])):
            app.draw_camera()
        app.shuffle_zones.assert_not_called()
        app.emu.inputs.before_frame(True)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)


if __name__ == "__main__":
    unittest.main()
