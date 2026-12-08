"""Read-only synthetic routing and real Tk controls, without devices."""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from anything_plays.control_playground import ControlPlayground
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, default_for
from anything_plays.libretro_input import TWO_PLAYER_SYSTEMS
from anything_plays.ui_control_playground import snapshot_playground, show_control_playground


class Var:
    def __init__(self, value): self.value = value
    def get(self): return self.value


def profile(system="snes", **extra):
    p = default_for(system, DEFAULT)
    p.update(color2_enabled=True, color2_player="Player 2", shuffle_enabled=False)
    p.update(extra)
    return p


def center(zones, name):
    l,t,r,b = zones[name]
    return ((l+r)/2,(t+b)/2)


class PlaygroundModelTests(unittest.TestCase):
    def test_all_console_routes_match_supported_second_port(self):
        for system in BUTTONS_BY_SYSTEM:
            p = profile(system)
            model = ControlPlayground(system,p)
            result = model.step(center(p["zones"],"A"),center(p["zones"],"B"))
            self.assertEqual(result.raw[0], ("A",))
            if system in TWO_PLAYER_SYSTEMS:
                self.assertEqual(result.raw[1], ("B",))
                self.assertFalse(result.secondary_blocked)
            else:
                self.assertEqual(result.raw[1], ())
                self.assertTrue(result.secondary_blocked)

    def test_shared_player_one_and_independent_mapping_and_geometry(self):
        p = profile(color2_player="Player 1")
        p["mapping2"] = dict(p["mapping"],B="X")
        p["zones2"] = {k:list(p["zones"][k]) for k in p["mapping"]}
        p["zones2"]["B"],p["zones2"]["A"] = p["zones2"]["A"],p["zones2"]["B"]
        model = ControlPlayground("snes",p)
        observed = model.step(center(p["zones"],"A"),center(p["zones2"],"B"))
        self.assertEqual(observed.zones,("A","B"))
        self.assertEqual(observed.confirmed,(("A","X"),()))

    def test_confirmation_loss_and_reset(self):
        p = profile(press_confirmation_frames=3)
        model = ControlPlayground("snes",p)
        a,b = center(p["zones"],"A"),center(p["zones"],"B")
        self.assertEqual(model.step(a,b).confirmed,((),()))
        self.assertEqual(model.step(a,b).confirmed,((),()))
        self.assertEqual(model.step(a,b).confirmed,(("A",),("B",)))
        self.assertEqual(model.step(a,None).confirmed,(("A",),()))
        self.assertEqual(model.step(a,b).confirmed,(("A",),()))
        self.assertEqual(model.reset().confirmed,((),()))

    def test_overlap_and_secondary_disabled_and_external_port(self):
        p=profile(cross_color_guard=True)
        a=center(p["zones"],"A")
        model=ControlPlayground("snes",p)
        result=model.step(a,a)
        self.assertEqual(result.suppressed,2)
        self.assertEqual(result.confirmed,((),()))
        p["color2_enabled"]=False
        self.assertEqual(ControlPlayground("snes",p).step(a,a).confirmed,(("A",),()))
        p.update(color2_enabled=True,cross_color_guard=False)
        r=ControlPlayground("snes",p,embedded=False).step(a,center(p["zones"],"B"))
        self.assertTrue(r.secondary_blocked)
        self.assertEqual(r.confirmed,(("A",),()))

    def test_shuffle_is_reported_never_changes_layout(self):
        p=profile(shuffle_enabled=True,press_confirmation_frames=2)
        model=ControlPlayground("snes",p)
        before=copy.deepcopy(model.profile)
        r=model.step(center(p["zones"],"Shuffle"),center(p["zones"],"A"))
        self.assertTrue(r.shuffle_seen)
        self.assertEqual(r.confirmed,((),()))
        self.assertEqual(model.profile,before)

    def test_snapshot_detached_and_only_routing_fields_retained(self):
        p=profile(zone_image="/private/art.png",rgb=[3,4,5])
        model=ControlPlayground("snes",p)
        self.assertNotIn("zone_image",model.profile)
        self.assertNotIn("rgb",model.profile)
        p["zones"]["A"][0]=.99
        self.assertNotEqual(p["zones"]["A"],model.profile["zones"]["A"])

    def test_invalid_positions_do_not_advance_confirmation(self):
        p=profile(press_confirmation_frames=2)
        model=ControlPlayground("snes",p)
        a=center(p["zones"],"A")
        for invalid in ((1,0),(-.1,0),(True,.5),(float("nan"),.5),(0,),("x",0)):
            with self.assertRaises(ValueError):
                model.step(a,invalid)
        self.assertEqual(model.step(a).confirmed,((),()))


def host(root=None):
    p=profile(press_confirmation_frames=2)
    return SimpleNamespace(
        root=root,cfg=p,system_key=Var("snes"),
        mapping_vars={key:Var(value) for key,value in p["mapping"].items()},
        color2_enabled=Var(True),color2_player=Var("Player 2"),
        shuffle_enabled=Var(False),camera_input_mode=Var("Held while visible"),
        uses_embedded_emulator=lambda:True,
        read_settings=Mock(side_effect=AssertionError("Must not mutate settings")),
        save_preferences=Mock(side_effect=AssertionError("Must not save")),
        stop_controls=Mock(side_effect=AssertionError("Must not alter live inputs")),
        emu=Mock(),
    )


class PlaygroundSnapshotTests(unittest.TestCase):
    def test_visible_mapping_used_without_mutating_live_app(self):
        app=host()
        before=copy.deepcopy(app.cfg)
        app.mapping_vars["A"]=Var("X")
        model=snapshot_playground(app)
        self.assertEqual(model.step(center(before["zones"],"A")).raw,(("X",),()))
        self.assertEqual(app.cfg,before)
        app.read_settings.assert_not_called()
        app.save_preferences.assert_not_called()
        app.stop_controls.assert_not_called()
        self.assertEqual(app.emu.mock_calls,[])

    def test_actual_tk_place_step_clear_and_no_live_actions(self):
        import tkinter as tk
        from tkinter import ttk
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("Actual Tk display unavailable")
        self.addCleanup(root.destroy)
        app=host(root)
        before=copy.deepcopy(app.cfg)
        win=show_control_playground(app)
        self.assertIsNotNone(win)
        root.update()
        def children(parent):
            for child in parent.winfo_children():
                yield child
                yield from children(child)
        widgets=list(children(win))
        board=next(w for w in widgets if isinstance(w,tk.Canvas))
        buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
        labels=[w for w in widgets if isinstance(w,ttk.Label)]
        def status():
            return " ".join(str(w.cget("text")) for w in labels)
        x,y=center(before["zones"],"A")
        board.event_generate("<Button-1>",x=int(x*board.winfo_width()),
                             y=int(y*board.winfo_height()))
        root.update()
        self.assertIn("P1 candidate: A",status())
        self.assertIn("P1 confirmed: idle",status())
        buttons["Step observation"].invoke()
        self.assertIn("P1 confirmed: A",status())
        buttons["Clear target"].invoke()
        self.assertIn("P1 confirmed: idle",status())
        buttons["Close"].invoke()
        self.assertIsNone(app._control_playground_window)
        self.assertEqual(app.cfg,before)
        app.stop_controls.assert_not_called()
        app.save_preferences.assert_not_called()
        self.assertEqual(app.emu.mock_calls,[])


if __name__ == "__main__":
    unittest.main()
