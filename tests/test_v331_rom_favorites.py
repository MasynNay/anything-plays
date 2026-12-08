"""Local favorite persistence, privacy, filter interaction and Tk organizer."""
import json
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from anything_plays.rom_favorites import FavoriteStore, favorite_id, MAX_FILE_BYTES
from test_v331_rom_shelf_fault_recovery import ShelfHost, Value


class StoreTests(unittest.TestCase):
    def test_explicit_persistence_scoped_by_console_and_path(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"favorites.json"
            store=FavoriteStore(path)
            one=Path(tmp)/"private"/"Same.gba"
            two=Path(tmp)/"other"/"Same.gba"
            self.assertEqual(store.load(),{})
            self.assertFalse(path.exists())
            self.assertEqual(store.set_favorite("gba",one,True),{favorite_id("gba",one)})
            store.set_favorite("gb",one,True)
            store.set_favorite("gba",two,True)
            self.assertEqual(len(FavoriteStore(path).load()["gba"]),2)
            raw=path.read_text()
            self.assertNotIn("Same.gba",raw)
            self.assertNotIn(str(one),raw)
            self.assertNotIn("private",raw)
            store.set_favorite("gba",one,False)
            self.assertEqual(store.load()["gba"],{favorite_id("gba",two)})
            store.clear_console("gba")
            self.assertEqual(set(store.load()),{"gb"})

    def test_invalid_data_is_not_replaced(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"favorites.json"
            store=FavoriteStore(path)
            for raw in (b"broken",b"{}",b"x"*(MAX_FILE_BYTES+1),
                        b'{"format":"anything-plays-rom-favorites","version":1,"favorites":{},"favorites":{}}'):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    store.set_favorite("gba","example.gba",True)
                self.assertEqual(path.read_bytes(),raw)

    def test_write_failure_preserves_prior_state(self):
        with TemporaryDirectory() as tmp:
            store=FavoriteStore(Path(tmp)/"favorites.json")
            store.set_favorite("gba","a.gba",True)
            before=store.path.read_bytes()
            with patch("anything_plays.rom_favorites.write_json_atomically",side_effect=OSError("disk")):
                with self.assertRaises(OSError):
                    store.set_favorite("gba","b.gba",True)
            self.assertEqual(store.path.read_bytes(),before)

    def test_linked_file_is_not_read_or_replaced(self):
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"target"
            target.write_text("private")
            path=Path(tmp)/"favorites.json"
            try:
                path.symlink_to(target)
            except (OSError,NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(ValueError):
                FavoriteStore(path).set_favorite("gba","a.gba",True)
            self.assertEqual(target.read_text(),"private")

    def test_unknown_console_and_invalid_flag(self):
        with TemporaryDirectory() as tmp:
            store=FavoriteStore(Path(tmp)/"favorites.json")
            with self.assertRaises(ValueError):
                store.set_favorite("bogus","a.gba",True)
            with self.assertRaises(ValueError):
                store.set_favorite("gba","a.gba",1)


class ShelfFilterTests(unittest.TestCase):
    def test_favorite_filter_combines_with_search_and_pagination(self):
        with TemporaryDirectory() as tmp:
            app=ShelfHost(tmp)
            app.preferences_path=Path(tmp)/"preferences.json"
            app.rom_search=Value("0059")
            app.rom_favorites_only=Value(True)
            app.rom_page_previous=Mock()
            app.rom_page_next=Mock()
            games=[Path(tmp)/f"Game {i:04}.gba" for i in range(100)]
            store=FavoriteStore(app.preferences_path.with_name("rom_favorites.json"))
            for i in (59,61):
                store.set_favorite("gba",games[i],True)
            q=Queue()
            q.put((games,None))
            app._poll_rom_scan(0,q)
            self.assertEqual(app._render_rom_batch.call_args.args[0],(games[59],))
            self.assertIn("2 favorite(s)",app.library_summary.get())
            app.rom_search.set("")
            app.change_rom_page(0)
            self.assertEqual(app._render_rom_batch.call_args.args[0],(games[59],games[61]))

    def test_corrupt_store_never_hides_library(self):
        with TemporaryDirectory() as tmp:
            app=ShelfHost(tmp)
            app.preferences_path=Path(tmp)/"preferences.json"
            app.rom_favorites_only=Value(True)
            app.preferences_path.with_name("rom_favorites.json").write_text("broken")
            q=Queue()
            q.put(([Path(tmp)/"a.gba"],None))
            app._poll_rom_scan(0,q)
            self.assertEqual(len(app._render_rom_batch.call_args.args[0]),1)
            self.assertIn("Favorites unavailable",app.library_summary.get())


class FavoritesTkTests(unittest.TestCase):
    def test_real_organizer_add_remove_and_stale_context(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        from anything_plays.ui_rom_favorites import show_rom_favorites
        try:
            root=tk.Tk()
        except Exception:
            self.skipTest("Actual Tk display unavailable")
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as tmp:
            app=SimpleNamespace(root=root)
            store=FavoriteStore(Path(tmp)/"favorites.json")
            games=[Path(tmp)/"Alpha.gba",Path(tmp)/"Beta.gba"]
            current=Mock(return_value=True)
            changed=Mock()
            win=show_rom_favorites(app,store,"gba",games,current=current,on_change=changed)
            def descendants(parent):
                for child in parent.winfo_children():
                    yield child
                    yield from descendants(child)
            listing=next(w for w in descendants(win) if isinstance(w,tk.Listbox))
            buttons={str(w.cget("text")):w for w in descendants(win) if isinstance(w,ttk.Button)}
            listing.selection_set(0)
            buttons["Add favorite"].invoke()
            self.assertEqual(store.load()["gba"],{favorite_id("gba",games[0])})
            self.assertIn("★",listing.get(0))
            current.return_value=False
            buttons["Remove favorite"].invoke()
            self.assertIn("gba",store.load())
            current.return_value=True
            buttons["Remove favorite"].invoke()
            self.assertEqual(store.load(),{})
            buttons["Close"].invoke()


if __name__=="__main__":
    unittest.main()
