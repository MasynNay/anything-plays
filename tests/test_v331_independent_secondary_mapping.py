"""Independent secondary mappings: portable persistence and native routing."""
import copy
import json
import unittest
from unittest.mock import patch

import numpy as np

from anything_plays.accessible_layouts import build_layout
from anything_plays.portable_profiles import make_bundle, parse_bundle, merge_portable_profile
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import (
    BUTTONS_BY_SYSTEM, DISABLED_MAPPING, default_for, normalize, fit_to_grid,
)
from anything_plays.libretro_input import IDS
from anything_plays.ui_named_presets import layout_preview
from test_v33_camera_generation import CameraFrameBoundaryTests


class IndependentMappingTests(unittest.TestCase):
    def test_old_profiles_keep_shared_mapping(self):
        for system in BUTTONS_BY_SYSTEM:
            profile = default_for(system, DEFAULT)
            self.assertNotIn("mapping2", normalize(system, profile, DEFAULT))
            self.assertNotIn("mapping2", make_bundle(system, profile)["profile"])

    def test_round_trip_all_consoles_and_restore_shared_mapping(self):
        for system in BUTTONS_BY_SYSTEM:
            profile = default_for(system, DEFAULT)
            profile.update(mapping2={"A": "B", "B": DISABLED_MAPPING},
                           zone_image="/private/image.png")
            clean = normalize(system, profile, DEFAULT)
            self.assertEqual(clean["mapping2"]["A"], "B")
            self.assertEqual(clean["mapping2"]["B"], DISABLED_MAPPING)
            bundle = make_bundle(system, clean)
            self.assertNotIn("/private", json.dumps(bundle))
            restored, _, _ = parse_bundle(json.dumps(bundle), selected_system=system)
            self.assertEqual(restored["mapping2"], clean["mapping2"])
            merged = merge_portable_profile(system, clean,
                make_bundle(system, default_for(system, DEFAULT))["profile"])
            self.assertNotIn("mapping2", merged)
            self.assertEqual(merged["zone_image"], "/private/image.png")

    def test_invalid_mappings_never_enable_unsupported_actions(self):
        original = default_for("gba", DEFAULT)
        for value in ([], {}, {"A": "C Right"}, {"unknown": "A"}, {"A": []}):
            profile = dict(original, mapping2=value)
            self.assertNotIn("mapping2", normalize("gba", profile, DEFAULT))
            with self.assertRaises(ValueError):
                make_bundle("gba", profile)

    def test_secondary_only_zone_is_visible_and_grid_fitted(self):
        profile = default_for("gba", DEFAULT)
        profile["color2_enabled"] = True
        profile["mapping"]["A"] = DISABLED_MAPPING
        profile["mapping2"] = dict(profile["mapping"], A="B")
        profile["zones"]["A"] = [0.01, 0.01, 0.02, 0.02]
        fit_to_grid(profile, "gba")
        rows = {name: (action, rect) for name, action, rect in layout_preview("gba", profile)}
        self.assertIn("A", rows)
        self.assertIn("2:B", rows["A"][0])
        self.assertNotEqual(rows["A"][1], (0.01, 0.01, 0.02, 0.02))

    def test_built_in_layout_reverts_to_shared_controls(self):
        original = default_for("snes", DEFAULT)
        original["mapping2"] = dict(original["mapping"], A="B")
        prior = copy.deepcopy(original)
        result = build_layout("snes", "actions", original)["profile"]
        self.assertNotIn("mapping2", result)
        self.assertEqual(original, prior)


class IndependentRoutingTests(unittest.TestCase):
    def draw(self, app, primary=True, secondary=True):
        contour = np.array([[[1,1]], [[2,1]], [[2,2]]], dtype=np.int32)
        # Both targets hit the same geometric zone. Only their mappings differ.
        one = [((45,60), contour)] if primary else []
        two = [((55,60), contour)] if secondary else []
        with patch("anything_plays.ui_camera.locate_targets", side_effect=(one,two)):
            app.draw_camera()
        app.emu.inputs.before_frame(True)

    def build(self, mode):
        app = CameraFrameBoundaryTests.build_scene(mode)
        app.cfg["mapping2"] = {"PrimaryZone":"X", "SecondaryZone":"Y"}
        return app

    def test_two_colors_in_same_zone_dispatch_independent_held_and_pulse_actions(self):
        for mode in ("Held while visible", "Pulse (classic)"):
            app = self.build(mode)
            self.draw(app)
            inputs = app.emu.inputs
            self.assertEqual(inputs.state(0,1,0,IDS["A"]), 1)
            self.assertEqual(inputs.state(1,1,0,IDS["X"]), 1)
            self.assertEqual(inputs.state(1,1,0,IDS["A"]), 0)
            self.assertEqual(inputs.state(0,1,0,IDS["X"]), 0)

    def test_cooperative_one_player_mapping_and_target_loss(self):
        app = self.build("Held while visible")
        app.color2_player.set("Player 1")
        self.draw(app)
        inputs = app.emu.inputs
        self.assertEqual(inputs.state(0,1,0,IDS["A"]), 1)
        self.assertEqual(inputs.state(0,1,0,IDS["X"]), 1)
        self.draw(app, secondary=False)
        self.assertEqual(inputs.state(0,1,0,IDS["A"]), 1)
        self.assertEqual(inputs.state(0,1,0,IDS["X"]), 0)

    def test_disabled_primary_zone_can_still_activate_secondary(self):
        app = self.build("Held while visible")
        app.mapping_vars["PrimaryZone"].set(DISABLED_MAPPING)
        self.draw(app)
        inputs = app.emu.inputs
        self.assertEqual(inputs.state(0,1,0,IDS["A"]), 0)
        self.assertEqual(inputs.state(1,1,0,IDS["X"]), 1)

    def test_unsupported_second_port_does_not_dispatch(self):
        app = self.build("Held while visible")
        app.system_key.set("gba")
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]), 1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["X"]), 0)


if __name__ == "__main__":
    unittest.main()
