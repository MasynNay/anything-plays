"""Recently played ordering is bounded, explicit and fenced to native sessions."""
from pathlib import Path
from threading import Event, Lock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from anything_plays.rom_favorites import favorite_id
from anything_plays.rom_recent import RecentRomHistory, record_displayed_game, MAX_RECENT_GAMES
from anything_plays.rom_shelf import select_rom_page, ROM_PAGE_SIZE


class RecentHistoryTests(unittest.TestCase):
    def setUp(self):
        self.history = RecentRomHistory()
        self.rom = "test/Example.gba"
        self.emu = SimpleNamespace(lock=Lock(), session_generation=4, running=True,
                                   stop_event=Event(), frame=object(), system="gba",
                                   rom=self.rom)
        self.app = SimpleNamespace(_recent_rom_history=self.history, _closing=False,
                                   emu=self.emu, current_rom=self.rom,
                                   system_key=SimpleNamespace(get=lambda: "gba"),
                                   uses_embedded_emulator=lambda: True)

    def test_off_by_default(self):
        self.assertFalse(record_displayed_game(self.app, 4))
        self.assertEqual(self.history.order("gba"), ())

    def test_confirmed_current_frame_records_once(self):
        self.history.set_enabled(True)
        self.assertTrue(record_displayed_game(self.app, 4))
        self.assertFalse(record_displayed_game(self.app, 4))
        self.assertEqual(self.history.order("gba"), (favorite_id("gba", self.rom),))

    def test_failed_or_stale_game_never_records(self):
        self.history.set_enabled(True)
        self.assertFalse(record_displayed_game(self.app, 3))
        for name, bad in (("running", False), ("frame", None), ("system", "snes"),
                          ("rom", "other.gba")):
            original = getattr(self.emu, name)
            setattr(self.emu, name, bad)
            self.assertFalse(record_displayed_game(self.app, 4), name)
            setattr(self.emu, name, original)
        self.emu.stop_event.set()
        self.assertFalse(record_displayed_game(self.app, 4))
        self.emu.stop_event.clear()
        self.app._closing = True
        self.assertFalse(record_displayed_game(self.app, 4))
        self.app._closing = False
        self.app.uses_embedded_emulator = lambda: False
        self.assertFalse(record_displayed_game(self.app, 4))
        self.assertEqual(self.history.order("gba"), ())

    def test_clear_does_not_readd_current_session(self):
        self.history.set_enabled(True)
        record_displayed_game(self.app, 4)
        self.history.clear()
        self.assertFalse(record_displayed_game(self.app, 4))
        self.assertEqual(self.history.order("gba"), ())
        self.emu.session_generation = 5
        self.assertTrue(record_displayed_game(self.app, 5))
        self.history.set_enabled(False)
        self.assertEqual(self.history.order("gba"), ())

    def test_recent_order_moves_replayed_game_and_isolates_console(self):
        self.history.set_enabled(True)
        self.history.record("gba", "a.gba", 1)
        self.history.record("gba", "b.gba", 2)
        self.history.record("snes", "a.sfc", 3)
        self.history.record("gba", "a.gba", 4)
        self.assertEqual(self.history.order("gba"), (
            favorite_id("gba", "a.gba"), favorite_id("gba", "b.gba")))
        self.assertEqual(self.history.order("snes"), (favorite_id("snes", "a.sfc"),))

    def test_global_bound_and_no_paths_in_entries(self):
        self.history.set_enabled(True)
        for index in range(MAX_RECENT_GAMES + 5):
            self.history.record("gba", f"Private Folder/{index}.gba", index)
        result = self.history.order("gba")
        self.assertEqual(len(result), MAX_RECENT_GAMES)
        self.assertEqual(result[0], favorite_id("gba", f"Private Folder/{MAX_RECENT_GAMES+4}.gba"))
        self.assertNotIn(favorite_id("gba", "Private Folder/0.gba"), result)
        self.assertNotIn("Private Folder", repr(self.history._entries))

    def test_optional_fault_never_escapes_render(self):
        self.history.set_enabled(True)
        self.emu.stop_event = Mock()
        self.emu.stop_event.is_set.side_effect = RuntimeError("device failure")
        self.assertFalse(record_displayed_game(self.app, 4))

    def test_no_disk_access_for_history(self):
        self.history.set_enabled(True)
        with patch.object(Path, "open", side_effect=AssertionError("open")), \
                patch.object(Path, "stat", side_effect=AssertionError("stat")):
            self.assertTrue(record_displayed_game(self.app, 4))


class RecentShelfTests(unittest.TestCase):
    def test_order_across_pages_and_search(self):
        games = tuple(Path(f"Quest {i:03}.gba") for i in range(120))
        recent = (games[119], games[80], games[72], Path("not discovered.gba"))
        first = select_rom_page(games, sort_mode="Recently played", recent=recent)
        self.assertEqual(first.games[:3], recent[:3])
        self.assertEqual(first.total, 120)
        all_games = tuple(game for index in range(first.pages)
                          for game in select_rom_page(games, index=index,
                                  sort_mode="Recently played", recent=recent).games)
        self.assertEqual(len(set(all_games)), len(games))
        self.assertEqual(len(first.games), ROM_PAGE_SIZE)
        match = select_rom_page(games, "quest 080", sort_mode="Recently played", recent=recent)
        self.assertEqual(match.games, (games[80],))

    def test_no_recent_entries_falls_back_to_title_order(self):
        games = (Path("Z.gba"), Path("A.gba"))
        self.assertEqual(select_rom_page(games, sort_mode="Recently played").games, games[::-1])


class RecentOrganizerTkTests(unittest.TestCase):
    def test_real_organizer_opt_in_clear_and_disable(self):
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_rom_favorites import show_rom_favorites
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        self.addCleanup(root.destroy)
        root.withdraw()
        history = RecentRomHistory()
        app = SimpleNamespace(root=root, _recent_rom_history=history)
        store = SimpleNamespace(load=lambda: {})
        changes = Mock()
        window = show_rom_favorites(app, store, "gba", (Path("Game.gba"),),
                                    current=lambda: True, on_change=changes)
        root.update_idletasks()

        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        widgets = list(descendants(window))
        toggle = next(w for w in widgets if isinstance(w, ttk.Checkbutton)
                      and w.cget("text") == "Remember recent games this session")
        clear = next(w for w in widgets if isinstance(w, ttk.Button)
                     and w.cget("text") == "Clear recent")
        self.assertFalse(history.enabled)
        toggle.invoke()
        self.assertTrue(history.enabled)
        history.record("gba", "Game.gba", 1)
        clear.invoke()
        self.assertEqual(history.order("gba"), ())
        history.record("gba", "Game.gba", 2)
        toggle.invoke()
        self.assertFalse(history.enabled)
        self.assertEqual(history.order("gba"), ())
        self.assertEqual(changes.call_count, 4)
        window.destroy()


if __name__ == "__main__":
    unittest.main()
