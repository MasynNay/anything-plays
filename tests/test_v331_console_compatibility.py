import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from anything_plays.console_compatibility import RouteObservation, inspect_routes, safe_report, resolve_embedded
from anything_plays.systems import SYSTEMS
from anything_plays.ui_console_compatibility import show_console_compatibility

class CompatibilityTests(unittest.TestCase):
    def test_all_18_and_redacted_faults(self):
        with TemporaryDirectory(prefix="private-user-data-") as d:
            core=Path(d)/"secret-core.so"
            core.write_bytes(b"synthetic")
            calls=[]
            def find(key):
                calls.append(key)
                if key=="n64":
                    raise OSError(str(core))
                return None if key=="snes" else core
            rows=inspect_routes(find)
            result=safe_report(rows)
            self.assertEqual(calls,list(SYSTEMS))
            self.assertEqual((result["located"],result["missing"],result["check_failed"]),(16,1,1))
            self.assertNotIn(str(core),json.dumps(result))
            self.assertFalse(result["gameplay_tested"])
            self.assertFalse(result["native_linkage_tested"])

    def test_cancellation_and_bad_snapshot(self):
        cancel=Event()
        def find(_):
            cancel.set()
        self.assertIsNone(inspect_routes(find,cancelled=cancel))
        rows=inspect_routes(lambda _: None)
        for bad in (rows[:-1],tuple(reversed(rows)),(RouteObservation("gb","/private"),)+rows[1:]):
            with self.assertRaises(ValueError):
                safe_report(bad)

    def test_uses_real_detached_gameplay_resolver(self):
        with patch("anything_plays.gba_emulator.Emulator.find_system_core",autospec=True) as find:
            find.return_value="fixture"
            self.assertEqual(resolve_embedded("n64"),"fixture")
            self.assertEqual(find.call_args.args[0].system,"n64")

    def test_real_tk_discovery_and_reopen_fence(self):
        try:
            root=tk.Tk()
        except tk.TclError:
            self.skipTest("No Tk display")
        self.addCleanup(root.destroy)
        root.withdraw()
        gate=Event()
        entered=Event()
        self.addCleanup(gate.set)
        app=SimpleNamespace(root=root,emu=SimpleNamespace(running=False),current_rom=None)
        def find(_):
            entered.set()
            gate.wait(3)
            return None
        def widgets(w):
            yield w
            for child in w.winfo_children():
                yield from widgets(child)
        def button(window,label):
            return next(w for w in widgets(window) if isinstance(w,ttk.Button) and w.cget("text")==label)
        def spin(predicate):
            until=time.monotonic()+5
            while time.monotonic()<until:
                root.update()
                if predicate():
                    return
                time.sleep(.02)
            self.fail("Tk/worker deadline exceeded")
        w=show_console_compatibility(app,resolver=find)
        self.assertIs(w,show_console_compatibility(app))
        button(w,"Check all consoles").invoke()
        spin(entered.is_set)
        button(w,"Close").invoke()
        w=show_console_compatibility(app,resolver=lambda _: None)
        button(w,"Check all consoles").invoke()
        self.assertFalse(app._console_matrix_worker_done.is_set())
        self.assertTrue(button(w,"Copy safe report").instate(("disabled",)))
        gate.set()
        spin(app._console_matrix_worker_done.is_set)
        button(w,"Check all consoles").invoke()
        spin(lambda: button(w,"Copy safe report").instate(("!disabled",)))
        table=next(x for x in widgets(w) if isinstance(x,ttk.Treeview))
        self.assertEqual(len(table.get_children()),18)
        self.assertEqual(table.item("n64","values")[1],"Core not located")
        self.assertEqual(app.current_rom,None)
        button(w,"Close").invoke()

if __name__=="__main__":
    unittest.main()
