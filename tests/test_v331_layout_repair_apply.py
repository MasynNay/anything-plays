"""Reviewed layout repair applies only geometry through the existing undo transaction."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from anything_plays.control_playground import ControlPlayground
from anything_plays.layout_repair import routing_signature, prepare_repair_profile, propose_grid_repair
from anything_plays.ui_control_playground import snapshot_playground
from test_v331_control_playground import profile, host


class RepairApplyModelTests(unittest.TestCase):
    def test_preserves_nonrouting_portable_settings(self):
        p=profile()
        p["zones"]["B"]=list(p["zones"]["A"])
        p["tolerance"]=47
        p["min_area"]=123
        m=ControlPlayground("snes",p)
        out=prepare_repair_profile("snes",p,m,routing_signature(m),0)
        self.assertEqual(out["tolerance"],47)
        self.assertEqual(out["min_area"],123)
        self.assertEqual(out["mapping"],p["mapping"])
        self.assertNotEqual(out["zones"],p["zones"])

    def test_refuses_changed_order_mapping_geometry_console_backend(self):
        p=profile()
        p["zones"]["B"]=list(p["zones"]["A"])
        m=ControlPlayground("snes",p)
        baseline=routing_signature(m)
        for mutate in (
            lambda q:q["mapping"].update(A="B"),
            lambda q:q["zones"].update(B=[0,0,.1,.1]),
            lambda q:q.update(zones=dict(reversed(list(q["zones"].items())))),
            lambda q:q.update(color2_enabled=False),
        ):
            q=copy.deepcopy(p)
            mutate(q)
            with self.assertRaises(ValueError):
                prepare_repair_profile("snes",q,ControlPlayground("snes",q),baseline,0)
        with self.assertRaises(ValueError):
            prepare_repair_profile("snes",p,ControlPlayground("snes",p,embedded=False),baseline,0)

    def test_noop_rejected(self):
        p=profile()
        m=ControlPlayground("snes",p)
        with self.assertRaises(ValueError):
            prepare_repair_profile("snes",p,m,routing_signature(m),0)


class RepairApplyTkTests(unittest.TestCase):
    def test_confirm_cancel_apply_undo_and_stale_modal(self):
        import tkinter as tk
        from tkinter import ttk
        from test_v331_named_presets_ui import Harness, descendants
        from anything_plays.ui_control_playground import show_control_playground
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("Actual Tk display unavailable")
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as tmp:
            app=Harness(root,Path(tmp))
            app.cfg["zones"]["B"]=list(app.cfg["zones"]["A"])
            app.cfg["tolerance"]=47
            app.profile_store.put("gba",app.cfg)
            app.mapping_vars={k:tk.StringVar(root,v) for k,v in app.cfg["mapping"].items()}
            app.color2_enabled=tk.BooleanVar(root,False)
            app.color2_player=tk.StringVar(root,"Player 2")
            app.shuffle_enabled=tk.BooleanVar(root,True)
            app.camera_input_mode=tk.StringVar(root,"Held while visible")
            app.uses_embedded_emulator=lambda:True
            before=copy.deepcopy(app.cfg)
            win=show_control_playground(app)
            def button(parent,label):
                return next(w for w in descendants(parent) if isinstance(w,ttk.Button)
                            and str(w.cget("text"))==label)
            button(win,"Layout inspector…").invoke()
            audit=win._layout_audit
            button(audit,"Preview conflict repair…").invoke()
            preview=next(w for w in audit.winfo_children() if isinstance(w,tk.Toplevel))
            action=button(preview,"Apply reviewed layout…")
            with patch("anything_plays.ui_profiles.messagebox.askyesno",return_value=False):
                action.invoke()
            app.stop_controls.assert_not_called()
            def changed(*a,**k):
                app.mapping_vars["A"].set("B")
                return True
            with patch("anything_plays.ui_profiles.messagebox.askyesno",side_effect=changed), patch(
                    "anything_plays.ui_profiles.messagebox.showerror"):
                action.invoke()
            app.stop_controls.assert_not_called()
            self.assertEqual(app.cfg,before)
            app.mapping_vars["A"].set("A")
            with patch("anything_plays.ui_profiles.messagebox.askyesno",return_value=True):
                action.invoke()
            app.stop_controls.assert_called_once()
            self.assertNotEqual(app.cfg["zones"],before["zones"])
            self.assertEqual(app.cfg["tolerance"],47)
            self.assertEqual(app.cfg["zone_image"],before["zone_image"])
            self.assertIsNone(app._control_playground_window)
            app.undo_profile_import()
            self.assertEqual(app.cfg["zones"],before["zones"])


if __name__=="__main__":
    unittest.main()
