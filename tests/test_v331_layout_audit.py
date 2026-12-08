"""Analytic area and ordering regressions, including real Tk."""
import copy
import unittest

from anything_plays.control_playground import ControlPlayground
from anything_plays.layout_audit import audit_layout
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, DISABLED_MAPPING
from anything_plays.tracking import zone_at
from test_v331_control_playground import profile, host


def custom(**extra):
    p=profile()
    p["zones"]={"A":[0,0,.75,1],"B":[.5,0,1,1]}
    p.update(extra)
    return p


class CoverageTests(unittest.TestCase):
    def test_exact_union_shadow_and_overlap(self):
        a=audit_layout(ControlPlayground("snes",custom()))
        rows={r.name:r for r in a.rows}
        self.assertAlmostEqual(a.covered,1)
        self.assertAlmostEqual(a.overlap,.25)
        self.assertAlmostEqual(rows["B"].nominal,.5)
        self.assertAlmostEqual(rows["B"].reachable,.25)
        self.assertEqual(rows["B"].blocked_by,("A",))
        self.assertEqual(rows["A"].overlaps,("B",))
        self.assertEqual(a.available_actions,("A","B"))

    def test_identical_and_multi_blocker_zones(self):
        p=custom(zones={"A":[0,0,.5,1],"B":[.5,0,1,1],"X":[0,0,1,1]})
        a=audit_layout(ControlPlayground("snes",p))
        x=a.rows[-1]
        self.assertTrue(x.shadowed)
        self.assertEqual(x.blocked_by,("A","B"))
        self.assertEqual(a.overlap,1)
        self.assertIn("X",a.absent_actions)

    def test_disabled_zone_never_wins_and_touching_is_not_overlap(self):
        p=custom(zones={"A":[0,0,1,1],"B":[0,0,.5,1],"X":[.5,0,1,1]})
        p["mapping"]["A"]=DISABLED_MAPPING
        a=audit_layout(ControlPlayground("snes",p))
        self.assertEqual(a.overlap,0)
        self.assertFalse(a.rows[0].enabled)
        self.assertFalse(a.rows[0].shadowed)
        self.assertEqual(a.available_actions,("B","X"))

    def test_partial_map_duplicate_actions_and_gaps(self):
        p=custom(zones={"A":[0,0,.25,.5],"B":[.75,0,1,.5]})
        p["mapping"]["B"]="A"
        a=audit_layout(ControlPlayground("snes",p))
        self.assertAlmostEqual(a.covered,.25)
        self.assertEqual(a.available_actions,("A",))
        self.assertIn("B",a.absent_actions)

    def test_all_default_profiles_have_no_positive_overlap_and_correct_actions(self):
        for system in BUTTONS_BY_SYSTEM:
            p=profile(system)
            model=ControlPlayground(system,p)
            a=audit_layout(model)
            self.assertAlmostEqual(a.overlap,0)
            self.assertEqual(a.available_actions,BUTTONS_BY_SYSTEM[system])
            self.assertFalse(any(r.shadowed for r in a.rows))

    def test_secondary_layout_and_unavailable_port(self):
        p=profile("snes")
        p["zones2"]={k:list(p["zones"][k]) for k in p["mapping"]}
        p["zones2"]["B"]=list(p["zones2"]["A"])
        p["mapping2"]=dict(p["mapping"],A="Y")
        model=ControlPlayground("snes",p)
        b=audit_layout(model,1)
        self.assertGreater(b.overlap,0)
        self.assertEqual(b.port,1)
        self.assertIn("Y",b.available_actions)
        self.assertNotIn("Shuffle",[r.name for r in b.rows])
        b=audit_layout(ControlPlayground("snes",p,embedded=False),1)
        self.assertTrue(b.port_blocked)
        self.assertEqual(b.available_actions,())

    def test_shuffle_precedence_and_disabled(self):
        p=custom(zones={"Shuffle":[0,0,1,1],"A":[0,0,1,1]},shuffle_enabled=True)
        a=audit_layout(ControlPlayground("snes",p))
        self.assertTrue(a.rows[-1].shadowed)
        self.assertEqual(a.available_actions,())
        p["shuffle_enabled"]=False
        self.assertEqual(audit_layout(ControlPlayground("snes",p)).available_actions,("A",))

    def test_cell_midpoints_match_real_first_hit_rule(self):
        p=custom(zones={"A":[.1,.1,.8,.9],"B":[.3,0,.7,.6],"X":[.5,.2,1,1]})
        m=ControlPlayground("snes",p)
        a=audit_layout(m)
        for cell in a.cells:
            l,t,r,b=cell.rectangle
            center=((l+r)/2*10000,(t+b)/2*10000)
            self.assertEqual(zone_at(center,(10000,10000),m.geometry(0),m.mapping(0),False),cell.winner)
        self.assertAlmostEqual(sum(r.reachable for r in a.rows),a.covered)

    def test_detached_and_validated(self):
        m=ControlPlayground("snes",custom(color2_enabled=False))
        before=copy.deepcopy(m.profile)
        self.assertEqual(audit_layout(m),audit_layout(m))
        self.assertEqual(m.profile,before)
        for color in (1,2,True):
            with self.assertRaises(ValueError):
                audit_layout(m,color)


class CoverageTkTests(unittest.TestCase):
    def test_inspector_table_and_secondary_view_are_read_only(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_control_playground import show_control_playground
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("Actual Tk display unavailable")
        self.addCleanup(root.destroy)
        app=host(root)
        before=copy.deepcopy(app.cfg)
        win=show_control_playground(app)
        def descendants(parent):
            for child in parent.winfo_children():
                yield child
                yield from descendants(child)
        next(w for w in descendants(win) if isinstance(w,ttk.Button)
             and str(w.cget("text"))=="Layout inspector…").invoke()
        lab=win._layout_audit
        table=next(w for w in descendants(lab) if isinstance(w,ttk.Treeview))
        self.assertGreater(len(table.get_children()),0)
        next(w for w in descendants(lab) if isinstance(w,ttk.Radiobutton)
             and str(w.cget("text"))=="Secondary object").invoke()
        self.assertGreater(len(table.get_children()),0)
        self.assertTrue(any("Player 2" in str(w.cget("text")) for w in descendants(lab)
                            if isinstance(w,ttk.Label)))
        lab.destroy()
        self.assertEqual(app.cfg,before)
        self.assertEqual(app.emu.mock_calls,[])
        app.save_preferences.assert_not_called()


if __name__=="__main__":
    unittest.main()
