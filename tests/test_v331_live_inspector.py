"""Tracking inspector: real routing decisions, no native or camera side effects."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from anything_plays.live_tracking_inspector import TrackingInspector, MAX_COUNT, clear_tracking_inspector
from anything_plays.libretro_input import IDS
from test_v331_press_confirmation import CameraConfirmationTests, target


def sample(probe,**extra):
    data=dict(system="snes",source="camera",armed=True,primary=1,secondary=1,
              suppressed=0,outside=0,candidates=(("A",),("B",)),eligible=(("A",),()),
              confirmation=2,shuffle=False,secondary_blocked=False,pulse=False)
    data.update(extra)
    return probe.record(probe.epoch,**data)


class InspectorModelTests(unittest.TestCase):
    def test_bounded_latest_observation_and_counts(self):
        p=TrackingInspector()
        for _ in range(2000):
            sample(p)
        self.assertEqual(p.observations,2000)
        self.assertEqual(p.pending,2000)
        self.assertEqual(p.latest.eligible,(("A",),()))
        p.observations=MAX_COUNT
        sample(p)
        self.assertEqual(p.observations,MAX_COUNT)
        self.assertFalse(hasattr(p,"history"))

    def test_invalid_fields_cannot_leak_arbitrary_text(self):
        p=TrackingInspector()
        for extra in ({"source":"private path"},{"system":"private"},{"primary":17},
                      {"outside":3},{"eligible":(("X",),())},
                      {"candidates":(("secret/path",),())},{"confirmation":True}):
            with self.assertRaises(ValueError):
                sample(p,**extra)
        self.assertIsNone(p.latest)
        self.assertEqual(p.observations,0)

    def test_preview_and_epoch_clear(self):
        p=TrackingInspector()
        sample(p,armed=False)
        self.assertEqual(p.latest.eligible,((),()))
        self.assertEqual(p.pending,0)
        old=p.epoch
        clear_tracking_inspector(SimpleNamespace(_tracking_inspector=p))
        self.assertIsNone(p.latest)
        self.assertEqual(p.observations,0)
        self.assertFalse(p.record(old,system="snes",source="camera",armed=True,
            primary=0,secondary=0,suppressed=0,outside=0,candidates=((),()),
            eligible=((),()),confirmation=1,shuffle=False,secondary_blocked=False,pulse=False))

    def test_empty_and_suppressed_are_different(self):
        p=TrackingInspector()
        sample(p,primary=0,secondary=0,candidates=((),()),eligible=((),()))
        sample(p,suppressed=2,candidates=((),()),eligible=((),()))
        self.assertEqual(p.no_targets,1)
        self.assertEqual(p.suppressed,2)


class InspectorCameraTests(unittest.TestCase):
    def build(self):
        app=CameraConfirmationTests().build()
        app._tracking_inspector=TrackingInspector()
        app.cap=object()
        return app

    def draw(self,app,a,b):
        with patch("anything_plays.ui_camera.locate_targets",side_effect=(a,b)):
            app.draw_camera()
        app.emu.inputs.before_frame(True)

    def test_confirmation_and_overlap_match_actual_native_buttons(self):
        app=self.build()
        probe=app._tracking_inspector
        a,b=target(45,60),target(145,60)
        self.draw(app,[a],[b])
        self.assertEqual(probe.latest.candidates,(("A",),("B",)))
        self.assertEqual(probe.latest.eligible,((),()))
        self.assertEqual(probe.latest.pending,2)
        self.draw(app,[a],[b])
        self.assertEqual(probe.latest.eligible,(("A",),("B",)))
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        app.cfg["cross_color_guard"]=True
        self.draw(app,[a],[a])
        self.assertEqual(probe.latest.suppressed,2)
        self.assertEqual(probe.latest.eligible,((),()))
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),0)

    def test_preview_reports_candidates_not_eligible_actions(self):
        app=self.build()
        app.armed=False
        app.cap=None
        self.draw(app,[target(45,60)],[])
        sample=app._tracking_inspector.latest
        self.assertEqual(sample.source,"preview")
        self.assertFalse(sample.armed)
        self.assertEqual(sample.candidates,(("A",),()))
        self.assertEqual(sample.eligible,((),()))

    def test_reentrant_native_disarm_rejects_old_observation(self):
        app=self.build()
        def locate(*a,**kw):
            app.emu.disarm()
            app.emu.armed=True
            return [target(45,60)]
        with patch("anything_plays.ui_camera.locate_targets",side_effect=locate):
            app.draw_camera()
        self.assertIsNone(app._tracking_inspector.latest)

    def test_reset_mid_frame_rejects_old_observation(self):
        app=self.build()
        def locate(*a,**kw):
            app._tracking_inspector.clear()
            return [target(45,60)]
        with patch("anything_plays.ui_camera.locate_targets",side_effect=locate):
            app.draw_camera()
        self.assertIsNone(app._tracking_inspector.latest)

    def test_optional_failure_and_disabled_path_do_not_change_delivery(self):
        app=self.build()
        app.cfg["press_confirmation_frames"]=1
        with patch.object(TrackingInspector,"record",side_effect=RuntimeError("private")):
            self.draw(app,[target(45,60)],[])
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)
        self.assertIsNone(app._tracking_inspector.latest)
        app._tracking_inspector=None
        with patch.object(TrackingInspector,"record") as record:
            self.draw(app,[target(45,60)],[])
        record.assert_not_called()
        self.assertEqual(app.emu.inputs.state(0,1,0,IDS["A"]),1)


class InspectorTkTests(unittest.TestCase):
    def test_open_reset_close_and_destroy_retire_collection(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_live_tracking_inspector import show_live_tracking_inspector
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("Actual Tk display unavailable")
        self.addCleanup(root.destroy)
        app=SimpleNamespace(root=root)
        win=show_live_tracking_inspector(app)
        probe=app._tracking_inspector
        self.assertIs(show_live_tracking_inspector(app),win)
        sample(probe)
        def descendants(parent):
            for w in parent.winfo_children():
                yield w
                yield from descendants(w)
        buttons={str(w.cget("text")):w for w in descendants(win) if isinstance(w,ttk.Button)}
        buttons["Reset observations"].invoke()
        self.assertIsNone(probe.latest)
        buttons["Close"].invoke()
        self.assertIsNone(app._tracking_inspector)
        win=show_live_tracking_inspector(app)
        win.destroy()
        self.assertIsNone(app._tracking_inspector)


if __name__=="__main__":
    unittest.main()
