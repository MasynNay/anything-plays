"""Detached conflict repair previews: shared and independent routing, real Tk."""
import copy
import unittest

from anything_plays.control_playground import ControlPlayground
from anything_plays.layout_repair import propose_grid_repair
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, DISABLED_MAPPING
from test_v331_control_playground import profile, host


class RepairTests(unittest.TestCase):
    def test_overlaps_removed_without_mapping_or_disabled_geometry_changes(self):
        p=profile()
        p["zones"]["B"]=list(p["zones"]["A"])
        p["mapping"]["X"]=DISABLED_MAPPING
        m=ControlPlayground("snes",p)
        before=copy.deepcopy(m.profile)
        r=propose_grid_repair(m)
        self.assertGreater(r.before[0].overlap,0)
        self.assertAlmostEqual(r.after[0].overlap,0)
        self.assertIn("B",r.after[0].available_actions)
        self.assertEqual(r.proposed.profile["mapping"],m.profile["mapping"])
        self.assertEqual(r.proposed.profile["zones"]["X"],m.profile["zones"]["X"])
        self.assertEqual(m.profile,before)
        self.assertNotEqual(r.changed,())

    def test_every_default_profile_unchanged(self):
        for system in BUTTONS_BY_SYSTEM:
            m=ControlPlayground(system,profile(system))
            r=propose_grid_repair(m)
            self.assertEqual(r.changed,())
            self.assertEqual(r.proposed.profile,m.profile)

    def test_shared_layout_includes_secondary_only_actions(self):
        p=profile()
        p["mapping"]["B"]=DISABLED_MAPPING
        p["mapping2"]=dict(p["mapping"],B="B")
        p["zones"]["B"]=list(p["zones"]["A"])
        m=ControlPlayground("snes",p)
        r=propose_grid_repair(m,1)
        self.assertTrue(r.shared)
        self.assertEqual([a.color for a in r.before],[0,1])
        self.assertTrue(all(a.overlap==0 for a in r.after))
        self.assertIn("B",r.after[1].available_actions)
        self.assertNotIn("B",r.after[0].available_actions)
        self.assertNotIn("zones2",r.proposed.profile)

    def test_independent_secondary_proposal_preserves_primary(self):
        p=profile()
        p["zones2"]={name:list(p["zones"][name]) for name in p["mapping"]}
        p["zones2"]["B"]=list(p["zones2"]["A"])
        m=ControlPlayground("snes",p)
        r=propose_grid_repair(m,1)
        self.assertFalse(r.shared)
        self.assertEqual(len(r.before),1)
        self.assertEqual(r.after[0].overlap,0)
        self.assertEqual(r.proposed.profile["zones"],m.profile["zones"])
        self.assertNotIn("Shuffle",r.proposed.profile["zones2"])

    def test_repeatable_no_actions_removed(self):
        for system in BUTTONS_BY_SYSTEM:
            p=profile(system)
            p["zones"]["B"]=list(p["zones"]["A"])
            m=ControlPlayground(system,p)
            a,b=propose_grid_repair(m),propose_grid_repair(m)
            self.assertEqual(a.changed,b.changed)
            self.assertEqual(a.proposed.profile,b.proposed.profile)
            for old,new in zip(a.before,a.after):
                self.assertTrue(set(old.available_actions).issubset(new.available_actions))
                self.assertEqual(new.overlap,0)

    def test_disabled_secondary_rejected(self):
        with self.assertRaises(ValueError):
            propose_grid_repair(ControlPlayground("snes",profile(color2_enabled=False)),1)


class RepairTkTests(unittest.TestCase):
    def test_preview_is_detached_and_closes(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_control_playground import show_control_playground
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("Actual Tk display unavailable")
        self.addCleanup(root.destroy)
        app=host(root)
        app.cfg["zones"]["B"]=list(app.cfg["zones"]["A"])
        before=copy.deepcopy(app.cfg)
        win=show_control_playground(app)
        def descendants(parent):
            for child in parent.winfo_children():
                yield child
                yield from descendants(child)
        def button(parent,label):
            return next(w for w in descendants(parent) if isinstance(w,ttk.Button)
                        and str(w.cget("text"))==label)
        button(win,"Layout inspector…").invoke()
        audit=win._layout_audit
        button(audit,"Preview conflict repair…").invoke()
        preview=next(w for w in audit.winfo_children() if isinstance(w,tk.Toplevel))
        root.update()
        self.assertEqual(len([w for w in descendants(preview) if isinstance(w,tk.Canvas)]),2)
        button(preview,"Close preview").invoke()
        self.assertEqual(app.cfg,before)
        app.save_preferences.assert_not_called()
        app.stop_controls.assert_not_called()
        self.assertEqual(app.emu.mock_calls,[])


if __name__=="__main__":
    unittest.main()
