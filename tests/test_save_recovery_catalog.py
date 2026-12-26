"""Recovery catalog safety boundaries and real Tk interaction checks."""
from pathlib import Path
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from anything_plays import save_recovery as recovery
from anything_plays import save_recovery_catalog as catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rom = self.root / "game.gba"
        self.rom.write_bytes(b"ROM bytes")
        self.adjacent = self.rom.with_suffix(".sav")
        self.adjacent.write_bytes(b"original progress")
        self.user = self.root / "user" / "game.sav"
        self.folder = self.root / "backups"
        self.folder.mkdir()
        self.packet = self.folder / "valid.apsave"
        for name, value in (("_fallback_path", lambda _rom: self.user),
                            ("_checked_native_save_path", lambda p: p),
                            ("private_candidate_scope", lambda: None)):
            mock = patch.object(recovery,name,side_effect=value)
            mock.start()
            self.addCleanup(mock.stop)
        recovery.create_backup(self.rom,"gba","adjacent",self.packet)

    def test_catalog_is_metadata_only_sorted_and_nonrecursive(self):
        (self.folder/"Z.APSAVE").write_bytes(b"not verified")
        (self.folder/"a.apsave").write_bytes(b"also not verified")
        nested = self.folder/"nested"
        nested.mkdir()
        (nested/"hidden.apsave").write_bytes(b"hidden")
        (self.folder/"note.txt").write_bytes(b"ignore")
        with patch.object(recovery,"_read_stable",side_effect=AssertionError):
            result = catalog.scan_backups(self.folder)
        self.assertEqual([e.path.name for e in result.entries],
                         ["a.apsave","valid.apsave","Z.APSAVE"])
        self.assertFalse(result.limited)
        self.assertEqual(result.examined,5)
        self.assertEqual(result.rejected,0)

    def test_scan_rejects_oversized_empty_and_directory_packets(self):
        (self.folder/"empty.apsave").touch()
        with (self.folder/"huge.apsave").open("wb") as f:
            f.truncate(catalog.MAX_PACKET_BYTES+1)
        (self.folder/"directory.apsave").mkdir()
        result=catalog.scan_backups(self.folder)
        self.assertEqual([e.path for e in result.entries],[self.packet])
        self.assertEqual(result.rejected,3)

    def test_file_and_directory_links_are_not_followed(self):
        other=self.root/"other.apsave"
        other.write_bytes(b"something")
        link=self.folder/"linked.apsave"
        linked_folder=self.root/"linked-folder"
        try:
            link.symlink_to(other)
            linked_folder.symlink_to(self.folder,target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(catalog.scan_backups(self.folder).rejected,1)
        with self.assertRaises(ValueError):
            catalog.scan_backups(linked_folder)
        with self.assertRaises(ValueError):
            catalog.preview_backup(self.rom,"gba",link)

    def test_hardlinked_packets_rejected(self):
        try:
            os.link(self.packet,self.folder/"copy.apsave")
        except OSError as exc:
            self.skipTest(str(exc))
        result=catalog.scan_backups(self.folder)
        self.assertEqual(result.entries,())
        self.assertEqual(result.rejected,2)

    def test_limits_include_unrelated_entries_and_packet_count(self):
        for index in range(5):
            (self.folder/f"{index}.txt").touch()
        with patch.object(catalog,"MAX_DIRECTORY_ENTRIES",3):
            result=catalog.scan_backups(self.folder)
        self.assertTrue(result.limited)
        self.assertEqual(result.examined,3)
        for index in range(5):
            (self.folder/f"{index}.apsave").write_bytes(b"x")
        with patch.object(catalog,"MAX_CATALOG_PACKETS",2):
            result=catalog.scan_backups(self.folder)
        self.assertTrue(result.limited)
        self.assertEqual(len(result.entries),2)

    def test_matching_rom_compares_both_candidates_without_writes(self):
        self.user.parent.mkdir()
        self.user.write_bytes(b"another save")
        before = {p:p.read_bytes() for p in (self.rom,self.adjacent,self.user,self.packet)}
        result=catalog.preview_backup(self.rom,"gba",self.packet)
        self.assertEqual(result.identity,"matching ROM bytes and scope")
        self.assertEqual([(x.origin,x.status) for x in result.comparisons],
                         [("user","different bytes"),("adjacent","same bytes")])
        self.assertEqual(before,{p:p.read_bytes() for p in before})

    def test_missing_current_saves_never_create_directory(self):
        self.adjacent.unlink()
        result=catalog.preview_backup(self.rom,"gba",self.packet)
        self.assertEqual([(x.origin,x.status) for x in result.comparisons],
                         [("user","missing"),("adjacent","missing")])
        self.assertFalse(self.user.parent.exists())
        self.assertFalse(self.adjacent.exists())

    def test_different_rom_and_console_do_not_inspect_saves(self):
        different=self.root/"different.gba"
        different.write_bytes(b"different ROM")
        other=self.root/"different.nes"
        other.write_bytes(b"other")
        with patch.object(recovery,"_paths",side_effect=AssertionError):
            result=catalog.preview_backup(different,"gba",self.packet)
            self.assertEqual(result.identity,"different ROM bytes")
            self.assertEqual(result.comparisons,())
            result=catalog.preview_backup(other,"nes",self.packet)
            self.assertEqual(result.identity,"different console")
            self.assertEqual(result.comparisons,())

    def test_same_rom_under_new_name_matches_by_bytes(self):
        renamed=self.root/"renamed.gba"
        renamed.write_bytes(self.rom.read_bytes())
        result=catalog.preview_backup(renamed,"gba",self.packet)
        self.assertEqual(result.identity,"matching ROM bytes and scope")

    def test_cross_scope_mismatch_never_reads_current_save_locations(self):
        with patch.object(recovery,"private_candidate_scope",return_value="candidate"), \
                patch.object(recovery,"_paths",side_effect=AssertionError):
            result=catalog.preview_backup(self.rom,"gba",self.packet)
        self.assertEqual(result.identity,"different build scope")
        self.assertEqual(result.comparisons,())

    def test_private_matching_scope_comparison_excludes_adjacent_save(self):
        self.user.parent.mkdir()
        self.user.write_bytes(b"private")
        private_packet=self.folder/"private.apsave"
        with patch.object(recovery,"private_candidate_scope",return_value="candidate"):
            recovery.create_backup(self.rom,"gba","user",private_packet)
            result=catalog.preview_backup(self.rom,"gba",private_packet)
        self.assertEqual(result.identity,"matching ROM bytes and scope")
        self.assertEqual([(x.origin,x.status) for x in result.comparisons],
                         [("user","same bytes")])
        self.assertEqual(self.adjacent.read_bytes(),b"original progress")

    def test_corrupted_packets_and_native_console_reject(self):
        raw=self.packet.read_bytes()
        self.packet.write_bytes(raw[:-1]+b"!")
        with patch.object(recovery,"_paths",side_effect=AssertionError):
            with self.assertRaises(ValueError):
                catalog.preview_backup(self.rom,"gba",self.packet)
            with self.assertRaises(ValueError):
                catalog.preview_backup(self.rom,"gamecube",self.packet)

    def test_observed_current_save_read_error_is_not_a_match(self):
        read=recovery._read_stable
        def flaky(path,limit):
            if path == self.adjacent:
                raise OSError("save no longer available")
            return read(path,limit)
        with patch.object(recovery,"_read_stable",side_effect=flaky):
            result=catalog.preview_backup(self.rom,"gba",self.packet)
        self.assertEqual(result.comparisons[1].status,"changed or unreadable")


class CatalogTkTests(unittest.TestCase):
    def test_catalog_selection_worker_and_stale_result_guard(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays import ui_save_recovery_catalog as ui
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK")=="1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors=[]
        root.report_callback_exception=lambda *args:errors.append(args)
        state={"ready":True}
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)
        def wait_for(predicate):
            until=time.monotonic()+4
            while not predicate() and time.monotonic()<until:
                root.update()
                time.sleep(.01)
            self.assertTrue(predicate())
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)
            rom=base/"game.gba"
            rom.write_bytes(b"rom")
            rom.with_suffix(".sav").write_bytes(b"progress")
            packet=base/"test.apsave"
            with patch.object(recovery,"_fallback_path",return_value=base/"missing.sav"), \
                    patch.object(recovery,"_checked_native_save_path",side_effect=lambda p:p), \
                    patch.object(recovery,"private_candidate_scope",return_value=None), \
                    patch.object(ui.filedialog,"askdirectory",return_value=str(base)):
                recovery.create_backup(rom,"gba","adjacent",packet)
                win=ui.show_save_catalog(root,"gba",rom,ready=lambda:state["ready"])
                widgets=list(descendants(win))
                table=next(w for w in widgets if isinstance(w,ttk.Treeview))
                buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
                label=next(w for w in widgets if isinstance(w,ttk.Label)
                           and w.cget("textvariable"))
                def status():
                    return str(root.getvar(label.cget("textvariable")))
                choose=buttons["Choose folder…"]
                compare=buttons["Compare selected…"]
                choose.invoke()
                wait_for(lambda:len(table.get_children())==1)
                check = buttons["Check listed backups"]
                self.assertFalse(check.instate(["disabled"]))
                check.invoke()
                wait_for(lambda: "Matching packets 1" in status())
                self.assertEqual(table.set(table.get_children()[0], "check"), "Match")
                table.selection_set(table.get_children()[0])
                compare.invoke()
                wait_for(lambda:"matching ROM bytes and scope" in status())
                self.assertIn("Beside ROM: same bytes",status())
                self.assertIn("test.apsave",status())
                readiness=buttons["Restore readiness…"]
                readiness.invoke()
                wait_for(lambda:"Restore readiness: UNCHANGED" in status())
                rom.with_suffix(".sav").write_bytes(b"changed!")
                readiness.invoke()
                # A byte-compatible GBA packet is outside the GB/GBC rollout.
                wait_for(lambda:"Restore readiness: BLOCKED" in status())
                self.assertIn("Linux GB/GBC",status())
                self.assertEqual(rom.with_suffix(".sav").read_bytes(),b"changed!")
                rom.with_suffix(".sav").write_bytes(b"progress")
                began=threading.Event()
                release=threading.Event()
                actual=ui.preview_backup
                def slow(*args):
                    began.set()
                    if not release.wait(4):
                        raise RuntimeError("timed out")
                    return actual(*args)
                with patch.object(ui,"preview_backup",side_effect=slow):
                    compare.invoke()
                    try:
                        wait_for(began.is_set)
                        self.assertTrue(compare.instate(["disabled"]))
                        state["ready"]=False
                    finally:
                        release.set()
                    wait_for(lambda:"Result discarded" in status())
                self.assertEqual(errors,[])
                self.assertEqual(rom.with_suffix(".sav").read_bytes(),b"progress")
                win.destroy()
