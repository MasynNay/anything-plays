"""Repeatable scenario comparisons: isolated state, bounded rows and real Tk."""
import copy
import unittest

from anything_plays.control_playground import ControlPlayground
from anything_plays.control_scenarios import SCENARIOS, MAX_OBSERVATIONS, run_scenario
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, DISABLED_MAPPING
from test_v331_control_playground import profile, center, host


class ScenarioTests(unittest.TestCase):
    def test_short_glitch_rejected_by_two_observations(self):
        model=ControlPlayground("snes",profile())
        a=run_scenario(model,"brief",1)
        b=run_scenario(model,"brief",2)
        self.assertEqual(a.confirmed_observations,1)
        self.assertEqual(b.confirmed_observations,0)
        self.assertEqual(b.delayed_button_observations,1)
        self.assertEqual(a.rows[-1].confirmed,((),()))
        self.assertEqual(b.rows[-1].confirmed,((),()))

    def test_hold_loss_immediate_release_and_confirmation_counts(self):
        model=ControlPlayground("snes",profile())
        for frames in range(1,6):
            r=run_scenario(model,"hold_loss",frames)
            self.assertEqual(r.confirmed_observations,7-frames)
            self.assertEqual(r.release_violations,0)
            self.assertEqual(r.rows[-2].confirmed,((),()))

    def test_overlap_uses_identical_positions_and_guard_is_independent(self):
        model=ControlPlayground("snes",profile())
        a=run_scenario(model,"two_colors",1,guard=False)
        b=run_scenario(model,"two_colors",1,guard=True)
        self.assertEqual([x.positions for x in a.rows],[x.positions for x in b.rows])
        self.assertEqual(a.suppressed_detections,0)
        self.assertEqual(b.suppressed_detections,4)
        self.assertTrue(all(x.confirmed==((),()) for x in b.rows if x.phase=="Overlap"))
        self.assertEqual(b.release_violations,0)

    def test_all_console_scenarios_repeatably_finish_and_do_not_stick(self):
        for system in BUTTONS_BY_SYSTEM:
            model=ControlPlayground(system,profile(system))
            for scenario,_ in SCENARIOS:
                with self.subTest(system=system,scenario=scenario):
                    r=run_scenario(model,scenario,3)
                    self.assertEqual(r,run_scenario(model,scenario,3))
                    self.assertLessEqual(len(r.rows),MAX_OBSERVATIONS)
                    self.assertEqual(r.rows[-1].confirmed,((),()))
                    self.assertEqual(r.release_violations,0)

    def test_no_usable_zone_or_disabled_color_has_clear_failure(self):
        p=profile()
        p["mapping"]=dict.fromkeys(p["mapping"],DISABLED_MAPPING)
        with self.assertRaisesRegex(ValueError,"No usable primary zone"):
            run_scenario(ControlPlayground("snes",p),"brief",1)
        with self.assertRaisesRegex(ValueError,"Enable the secondary"):
            run_scenario(ControlPlayground("snes",profile(color2_enabled=False)),"two_colors",1)

    def test_current_manual_simulation_is_not_advanced_or_changed(self):
        p=profile(press_confirmation_frames=2)
        model=ControlPlayground("snes",p)
        point=center(p["zones"],"A")
        self.assertEqual(model.step(point).confirmed,((),()))
        before=copy.deepcopy(model.profile)
        run_scenario(model,"intermittent",5,guard=True)
        self.assertEqual(model.profile,before)
        self.assertEqual(model.step(point).confirmed,(("A",),()))

    def test_reject_invalid_options(self):
        model=ControlPlayground("snes",profile())
        for frames in (0,6,True,"2"):
            with self.assertRaises(ValueError):
                run_scenario(model,"brief",frames)
        with self.assertRaises(ValueError):
            run_scenario(model,"unknown",1)
        with self.assertRaises(ValueError):
            run_scenario(model,"brief",1,guard=1)


class ScenarioTkTests(unittest.TestCase):
    def test_comparison_window_isolated_and_repeatable(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_control_playground import show_control_playground
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("No actual Tk display")
        self.addCleanup(root.destroy)
        app=host(root)
        before=copy.deepcopy(app.cfg)
        win=show_control_playground(app)
        def descendants(parent):
            for child in parent.winfo_children():
                yield child
                yield from descendants(child)
        next(w for w in descendants(win) if isinstance(w,ttk.Button)
             and str(w.cget("text"))=="Scenario lab…").invoke()
        lab=win._scenario_lab
        buttons={str(w.cget("text")):w for w in descendants(lab) if isinstance(w,ttk.Button)}
        table=next(w for w in descendants(lab) if isinstance(w,ttk.Treeview))
        buttons["Run comparison"].invoke()
        data=[table.item(i,"values") for i in table.get_children()]
        self.assertEqual(len(data),4)
        buttons["Run comparison"].invoke()
        self.assertEqual(data,[table.item(i,"values") for i in table.get_children()])
        buttons["Close"].invoke()
        self.assertEqual(app.cfg,before)
        self.assertEqual(app.emu.mock_calls,[])
        app.stop_controls.assert_not_called()
        app.save_preferences.assert_not_called()


if __name__=="__main__":
    unittest.main()
