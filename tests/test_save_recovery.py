"""Recovery packets protect original saves and verify bounded payloads."""
import hashlib
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from anything_plays.save_recovery import (
    MAGIC, create_backup, inspect_saves, verify_backup, MAX_SAVE_RAM_BYTES,
)
from anything_plays.ui_save_recovery import offline


class SaveRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.rom=self.root/"game.gba"
        self.rom.write_bytes(b"test ROM")
        self.adjacent=self.rom.with_suffix(".sav")
        self.fallback=self.root/"user"/"game-hash.sav"
        for name,value in (("_fallback_path",lambda _rom:self.fallback),
                           ("_checked_native_save_path",lambda path:path),
                           ("private_candidate_scope",lambda:None)):
            patcher=patch("anything_plays.save_recovery."+name,side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_inventory_does_not_create_directories_or_read_data(self):
        self.adjacent.write_bytes(b"progress")
        with patch("anything_plays.save_recovery._read_stable",side_effect=AssertionError):
            candidates=inspect_saves(self.rom,"gba")
        self.assertEqual([(x.origin,x.status,x.size) for x in candidates],
                         [("user","missing",0),("adjacent","available",8)])
        self.assertFalse(self.fallback.parent.exists())

    def test_roundtrip_and_no_overwrite(self):
        payload=b"progress"
        self.adjacent.write_bytes(payload)
        target=self.root/"backup.apsave"
        metadata=create_backup(self.rom,"gba","adjacent",target)
        self.assertEqual(metadata,verify_backup(target))
        self.assertEqual(metadata["rom_sha256"],hashlib.sha256(b"test ROM").hexdigest())
        self.assertEqual(metadata["save_sha256"],hashlib.sha256(payload).hexdigest())
        self.assertEqual(metadata["bytes"],len(payload))
        raw=target.read_bytes()
        self.assertTrue(raw.endswith(payload))
        self.assertEqual(self.adjacent.read_bytes(),payload)
        with self.assertRaises(FileExistsError):
            create_backup(self.rom,"gba","adjacent",target)
        self.assertEqual(target.read_bytes(),raw)

    def test_private_inventory_never_uses_adjacent_stable_save(self):
        self.adjacent.write_bytes(b"stable")
        self.fallback.parent.mkdir()
        self.fallback.write_bytes(b"private")
        target=self.root/"private.apsave"
        with patch("anything_plays.save_recovery.private_candidate_scope",
                   return_value="3.3.1-candidate"):
            self.assertEqual([x.origin for x in inspect_saves(self.rom,"gba")],["user"])
            with self.assertRaises(ValueError):
                create_backup(self.rom,"gba","adjacent",target)
            self.assertFalse(target.exists())
            meta=create_backup(self.rom,"gba","user",target)
        self.assertEqual(meta["scope"],"private")
        self.assertEqual(meta["save_sha256"],hashlib.sha256(b"private").hexdigest())
        self.assertEqual(self.adjacent.read_bytes(),b"stable")

    def test_both_sources_are_explicit_and_independent(self):
        self.adjacent.write_bytes(b"old")
        self.fallback.parent.mkdir()
        self.fallback.write_bytes(b"new")
        for origin,expected in (("user",b"new"),("adjacent",b"old")):
            target=self.root/(origin+".apsave")
            info=create_backup(self.rom,"gba",origin,target)
            self.assertEqual(info["save_sha256"],hashlib.sha256(expected).hexdigest())

    def test_native_and_invalid_rom_scope_rejected(self):
        for system in ("ngp","ngpc","n64","gamecube","nes","unknown"):
            with self.subTest(system=system),self.assertRaises(ValueError):
                inspect_saves(self.rom,system)

    def test_zero_and_oversized_sources_rejected(self):
        target=self.root/"backup.apsave"
        for size in (0,MAX_SAVE_RAM_BYTES+1):
            with self.adjacent.open("wb") as stream:
                stream.truncate(size)
            self.assertEqual(inspect_saves(self.rom,"gba")[1].status,"invalid size")
            with self.assertRaises(ValueError):
                create_backup(self.rom,"gba","adjacent",target)
            self.assertFalse(target.exists())

    def test_links_rejected(self):
        original=self.root/"actual.sav"
        original.write_bytes(b"progress")
        try:
            os.link(original,self.adjacent)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(inspect_saves(self.rom,"gba")[1].status,"linked or nonregular")
        with self.assertRaises(ValueError):
            create_backup(self.rom,"gba","adjacent",self.root/"backup.apsave")
        self.assertEqual(original.read_bytes(),b"progress")

    def test_tampering_truncation_and_bad_header_rejected(self):
        self.adjacent.write_bytes(b"progress")
        target=self.root/"backup.apsave"
        create_backup(self.rom,"gba","adjacent",target)
        raw=target.read_bytes()
        for corrupted in (raw[:-1],raw[:-1]+b"!",MAGIC+b"\xff"*4+b"x",b"not a backup"):
            target.write_bytes(corrupted)
            with self.assertRaises(ValueError):
                verify_backup(target)
        self.assertEqual(self.adjacent.read_bytes(),b"progress")

    def test_failed_flush_cleans_partial_export(self):
        self.adjacent.write_bytes(b"progress")
        target=self.root/"backup.apsave"
        with patch("anything_plays.save_recovery.os.fsync",side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                create_backup(self.rom,"gba","adjacent",target)
        self.assertFalse(target.exists())
        self.assertEqual(self.adjacent.read_bytes(),b"progress")

    def test_offline_guard(self):
        app=SimpleNamespace(emu=SimpleNamespace(running=False,launching=False,thread=None),
                            _closing=False,external_process=None)
        self.assertTrue(offline(app))
        app.emu.running=True
        self.assertFalse(offline(app))
        app.emu.running=False
        app.emu.launching=True
        self.assertFalse(offline(app))
        app.emu.launching=False
        app.emu.thread=SimpleNamespace(is_alive=lambda:True)
        self.assertFalse(offline(app))
        app.emu.thread=None
        app.external_process=SimpleNamespace(poll=lambda:None)
        self.assertFalse(offline(app))
        app.external_process=None
        app._closing=True
        self.assertFalse(offline(app))


class RecoveryTkTests(unittest.TestCase):
    def test_actual_selected_game_backup_and_guard(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_save_recovery import show_save_recovery
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK")=="1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors=[]
        root.report_callback_exception=lambda *args:errors.append(args)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            rom=base/"game.gba"
            rom.write_bytes(b"rom")
            rom.with_suffix(".sav").write_bytes(b"progress")
            target=base/"backup.apsave"
            app=SimpleNamespace(emu=SimpleNamespace(running=True,launching=False,thread=None),
                                _closing=False,external_process=None)
            with patch("anything_plays.save_recovery._fallback_path",return_value=base/"missing.sav"), \
                    patch("anything_plays.save_recovery._checked_native_save_path",side_effect=lambda p:p), \
                    patch("anything_plays.save_recovery.private_candidate_scope",return_value=None), \
                    patch("anything_plays.ui_save_recovery.messagebox.askyesno",return_value=True), \
                    patch("anything_plays.ui_save_recovery.filedialog.asksaveasfilename",return_value=str(target)):
                win=show_save_recovery(app,root,"gba",rom,current=lambda:True)
                def descendants(w):
                    for child in w.winfo_children():
                        yield child
                        yield from descendants(child)
                widgets=list(descendants(win))
                table=next(w for w in widgets if isinstance(w,ttk.Treeview))
                table.selection_set("adjacent")
                buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
                buttons["Back up selected…"].invoke()
                self.assertFalse(target.exists())
                app.emu.running=False
                buttons["Back up selected…"].invoke()
                self.assertEqual(verify_backup(target)["bytes"],8)
                with patch("anything_plays.ui_save_recovery.filedialog.askopenfilename",
                           return_value=str(target)):
                    buttons["Verify backup…"].invoke()
                self.assertEqual(errors,[])
                self.assertEqual(rom.with_suffix(".sav").read_bytes(),b"progress")
                win.destroy()


if __name__=="__main__":
    unittest.main()
