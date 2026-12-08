"""Search and page the completed bounded discovery list, without scanning again."""
from pathlib import Path
from queue import Queue
import unittest
from unittest.mock import Mock, patch

from anything_plays.rom_shelf import ROM_PAGE_SIZE, select_rom_page
from anything_plays.ui_library import LibraryMixin
from test_v331_rom_shelf_fault_recovery import ShelfHost, Value


class RomPageTests(unittest.TestCase):
    def setUp(self):
        self.games = [Path(f"library/Game {i:04}.gba") for i in range(2000)]

    def test_every_discovered_title_is_reachable_in_order(self):
        collected = []
        first = select_rom_page(self.games)
        for i in range(first.pages):
            page = select_rom_page(self.games, "", i)
            self.assertLessEqual(len(page.games), ROM_PAGE_SIZE)
            collected.extend(page.games)
        self.assertEqual(collected, self.games)
        self.assertEqual(select_rom_page(self.games, "1999").games, (self.games[-1],))

    def test_casefold_words_separators_and_unicode(self):
        games = [Path("Straße_HERO-Quest.gba"), Path("hero.gba"), Path("別のゲーム.gba")]
        self.assertEqual(select_rom_page(games, "quest STRASSE").games, (games[0],))
        self.assertEqual(select_rom_page(games, "別の").games, (games[2],))
        self.assertEqual(select_rom_page(games, "not present").total, 0)

    def test_page_clamp_and_empty_result(self):
        self.assertEqual(select_rom_page(self.games, "", -99).index, 0)
        last = select_rom_page(self.games, "", 999)
        self.assertEqual(last.index, last.pages - 1)
        empty = select_rom_page(self.games, "missing", 20)
        self.assertEqual((empty.index, empty.pages, empty.games), (0, 1, ()))

    def test_search_is_title_only_and_never_uses_disk(self):
        with patch.object(Path, "open", side_effect=AssertionError("ROM opened")), \
             patch.object(Path, "stat", side_effect=AssertionError("ROM stat")):
            self.assertEqual(select_rom_page(self.games, "library").total, 0)
            self.assertEqual(select_rom_page(self.games, "0010").games, (self.games[10],))


class ShelfNavigationTests(unittest.TestCase):
    def host(self):
        app = ShelfHost("synthetic")
        app.rom_search = Value("")
        app.rom_page_previous = Mock()
        app.rom_page_next = Mock()
        result = Queue()
        result.put(([Path(f"Game {i:04}.gba") for i in range(600)], None))
        app._poll_rom_scan(0, result)
        return app

    def test_filter_and_navigation_do_not_rescan(self):
        app = self.host()
        with patch("anything_plays.ui_library.scan_rom_directory",
                   side_effect=AssertionError("Filter must not rescan")):
            app.change_rom_page(1)
            self.assertEqual(app._render_rom_batch.call_args.args[0][0].stem, "Game 0048")
            app.rom_search.set("0599")
            app.on_rom_search_changed()
            app.root.after.call_args.args[1]()
            self.assertEqual([p.stem for p in app._render_rom_batch.call_args.args[0]],
                             ["Game 0599"])
            self.assertIn("1 match(es)", app.library_summary.get())
            app.rom_page_next.configure.assert_called_with(state="disabled")

    def test_rapid_filter_rejects_old_callback(self):
        app = self.host()
        app.rom_search.set("0001")
        app.on_rom_search_changed()
        old = app.root.after.call_args.args[1]
        app.rom_search.set("0599")
        app.on_rom_search_changed()
        new = app.root.after.call_args.args[1]
        count = app._render_rom_batch.call_count
        old()
        self.assertEqual(app._render_rom_batch.call_count, count)
        new()
        self.assertEqual(app._render_rom_batch.call_args.args[0][0].stem, "Game 0599")

    def test_old_render_cannot_add_cartridges_after_page_change(self):
        app = self.host()
        old_games, _, generation = app._render_rom_batch.call_args.args
        app.change_rom_page(1)
        with patch("anything_plays.ui_library.ttk.Frame",
                   side_effect=AssertionError("Stale page created a tile")):
            LibraryMixin._render_rom_batch(app, old_games, 12, generation)

    def test_old_filter_cannot_replace_new_scan(self):
        app = self.host()
        app.rom_search.set("0599")
        app.on_rom_search_changed()
        callback = app.root.after.call_args.args[1]
        app._rom_scan_generation += 1
        app._rom_results_ready = False
        count = app._render_rom_batch.call_count
        callback()
        self.assertEqual(app._render_rom_batch.call_count, count)


class RealTkShelfTests(unittest.TestCase):
    def test_real_widgets_search_and_page(self):
        import tkinter as tk
        from tkinter import ttk
        from PIL import Image
        try:
            root = tk.Tk()
            root.withdraw()
        except Exception:
            self.skipTest("Real Tk display unavailable")
        self.addCleanup(root.destroy)
        app = ShelfHost("synthetic")
        app.root = root
        app.library_grid = ttk.Frame(root)
        app.library_canvas = tk.Canvas(root)
        app.library_summary = tk.StringVar(root)
        app.rom_search = tk.StringVar(root)
        app.theme_name = Value("Dark")
        app.THEMES = {"Dark": ("unused", "#101010")}
        app.rom_page_previous = ttk.Button(root, command=lambda: app.change_rom_page(-1))
        app.rom_page_next = ttk.Button(root, command=lambda: app.change_rom_page(1))
        app._render_rom_batch = LibraryMixin._render_rom_batch.__get__(app)
        app.cartridge_image = lambda *args: Image.new("RGBA", (20, 20))
        app.rom_search.trace_add("write", app.on_rom_search_changed)
        result = Queue()
        result.put(([Path(f"Game {i:04}.gba") for i in range(60)], None))
        with patch("anything_plays.ui_library.find_cover_art", return_value=None):
            app._poll_rom_scan(0, result)
            self.assertEqual(len(app.library_images), 12)
            app.rom_page_next.invoke()
            self.assertEqual(len(app.library_images), 12)
            self.assertIn("Page 2/2", app.library_summary.get())
            self.assertEqual(app.rom_page_next.cget("state"), "disabled")
            app.rom_search.set("0059")
            root.after(180, root.quit)
            root.mainloop()
            self.assertEqual(len(app.library_images), 1)
            self.assertIn("1 match(es)", app.library_summary.get())
            self.assertEqual(len(app.library_grid.winfo_children()), 1)


if __name__ == "__main__":
    unittest.main()
