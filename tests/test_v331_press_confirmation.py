"""Consecutive camera-observation confirmation and native input integration."""
import json
import unittest
from unittest.mock import patch, Mock

import numpy as np
from anything_plays.press_confirmation import PressConfirmation, confirmed_frame_count
from anything_plays.portable_profiles import make_bundle, parse_bundle, merge_portable_profile
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, default_for, normalize
from anything_plays.settings_defaults import DEFAULT
from anything_plays.libretro_input import IDS
from test_v33_camera_generation import CameraFrameBoundaryTests


class ConfirmationTests(unittest.TestCase):
    def test_each_port_and_button_confirm_independently(self):
        gate = PressConfirmation()
        observed = {0: {"A", "B"}, 1: {"A"}}
        self.assertEqual(gate.update(observed, 3, "session"), {0:set(),1:set()})
        gate.update({0:{"A"},1:{"A"}},3,"session")
        self.assertEqual(gate.update(observed,3,"session"), {0:{"A"},1:{"A"}})
        self.assertEqual(gate.update(observed,3,"session"), {0:{"A"},1:{"A"}})
        self.assertEqual(gate.update(observed,3,"session"), observed)

    def test_release_immediate_and_reentry_requires_full_confirmation(self):
        gate = PressConfirmation()
        one = {0:{"A"},1:{"B"}}
        gate.update(one,2,1)
        self.assertEqual(gate.update(one,2,1),one)
        self.assertEqual(gate.update({0:{"A"},1:set()},2,1),{0:{"A"},1:set()})
        self.assertEqual(gate.update(one,2,1),{0:{"A"},1:set()})
        self.assertEqual(gate.update(one,2,1),one)

    def test_context_change_and_immediate_mode_clear_history(self):
        gate = PressConfirmation()
        one = {0:{"A"},1:set()}
        gate.update(one,2,"old")
        self.assertEqual(gate.update(one,2,"new"),{0:set(),1:set()})
        self.assertEqual(gate.update(one,1,"new"),one)
        self.assertEqual(gate.counts,{})
        self.assertEqual(gate.update(one,2,"new"),{0:set(),1:set()})

    def test_counts_are_bounded_and_never_retain_missing_buttons(self):
        gate = PressConfirmation()
        for i in range(200):
            buttons = {0:{str(i)},1:{"B"}}
            gate.update(buttons,5,"session")
            self.assertLessEqual(len(gate.counts),2)
        self.assertEqual(gate.counts[(1,"B")],5)
        gate.update({0:set(),1:set()},5,"session")
        self.assertEqual(gate.counts,{})

    def test_settings_roundtrip_and_legacy_default_for_every_console(self):
        for system in BUTTONS_BY_SYSTEM:
            old = default_for(system,DEFAULT)
            self.assertNotIn("press_confirmation_frames", normalize(system,old,DEFAULT))
            enabled = dict(old,press_confirmation_frames=3)
            bundle = make_bundle(system,enabled)
            restored,_,_ = parse_bundle(json.dumps(bundle),selected_system=system)
            self.assertEqual(restored["press_confirmation_frames"],3)
            merged = merge_portable_profile(system,enabled,make_bundle(system,old)["profile"])
            self.assertNotIn("press_confirmation_frames",merged)
            for invalid in (True,0,6,"3",3.5,None):
                self.assertEqual(confirmed_frame_count(invalid),1)
                self.assertNotIn("press_confirmation_frames",normalize(system,dict(old,press_confirmation_frames=invalid),DEFAULT))
                with self.assertRaises(ValueError):
                    make_bundle(system,dict(old,press_confirmation_frames=invalid))


def target(x,y):
    return ((x,y),np.array([[[x-5,y-5]],[[x+5,y-5]],[[x+5,y+5]],[[x-5,y+5]]],dtype=np.int32))


class CameraConfirmationTests(unittest.TestCase):
    def build(self,mode="Held while visible"):
        app = CameraFrameBoundaryTests.build_scene(mode)
        app.cfg["press_confirmation_frames"] = 2
        return app

    def draw(self,app,left=True,right=True):
        a = [target(45,60)] if left else []
        b = [target(145,60)] if right else []
        with patch("anything_plays.ui_camera.locate_targets",side_effect=(a,b)):
            app.draw_camera()
        app.emu.inputs.before_frame(True)

    def test_held_and_pulse_require_two_observations(self):
        for mode in ("Held while visible","Pulse (classic)"):
            with self.subTest(mode=mode):
                app = self.build(mode)
                self.draw(app)
                self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)
                self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),0)
                self.assertIn("Confirming 2 button(s)",app.action.get())
                self.draw(app)
                self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
                self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)

    def test_held_loss_releases_one_port_immediately(self):
        app = self.build()
        self.draw(app)
        self.draw(app)
        self.draw(app,right=False)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),0)
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),0)
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),1)

    def test_native_generation_change_revokes_pending_confirmation(self):
        app = self.build()
        self.draw(app)
        app.emu.disarm()
        app.emu.armed = True
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)

    def test_mapping_change_revokes_pending_confirmation(self):
        app = self.build()
        self.draw(app)
        app.mapping_vars["PrimaryZone"].set("X")
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["X"]),0)
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["X"]),1)

    def test_overlap_suppression_releases_and_restarts_confirmation(self):
        app = self.build()
        app.cfg["cross_color_guard"] = True
        self.draw(app)
        self.draw(app)
        with patch("anything_plays.ui_camera.locate_targets",side_effect=([target(45,60)],[target(45,60)])):
            app.draw_camera()
        app.emu.inputs.before_frame(True)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)
        self.assertEqual(app.emu.inputs.state(1,1,0,IDS["B"]),0)
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)
        self.draw(app)
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)


if __name__ == "__main__":
    unittest.main()
