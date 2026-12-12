"""Regression checks for sorted, bounded, local-only ROM browsing."""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from anything_plays.rom_library import scan_rom_directory
from anything_plays.rom_shelf import ROM_PAGE_SIZE, ROM_SORT_MODES, select_rom_page


class RomSortTests(unittest.TestCase):
    def test_ordering_applies_to_all_matches_before_pagination(self):
        games = tuple(Path(f"Game {i:04}.gba") for i in range(2000))
        first = select_rom_page(games, "game", sort_mode=ROM_SORT_MODES[1])
        self.assertEqual(first.games[0], games[-1])
        self.assertEqual(first.total, 2000)
        all_games = tuple(game for index in range(first.pages)
                          for game in select_rom_page(
                              games, "game", index, sort_mode=ROM_SORT_MODES[1]).games)
        self.assertEqual(all_games, games[::-1])
        self.assertEqual(len(set(all_games)), len(games))

    def test_favorites_first_composes_with_search_and_pages(self):
        games = tuple(Path(f"Quest {i:03}.gba") for i in range(150))
        favorites = set(games[90:145]) | {Path("Missing.gba")}
        page = select_rom_page(games, "quest", sort_mode=ROM_SORT_MODES[2],
                               favorites=favorites)
        self.assertEqual(page.games, games[90:90 + ROM_PAGE_SIZE])
        next_page = select_rom_page(games, "quest", 1, sort_mode=ROM_SORT_MODES[2],
                                    favorites=favorites)
        self.assertEqual(next_page.games[:7], games[138:145])
        self.assertEqual(next_page.games[7], games[0])
        filtered = select_rom_page(games, "quest 001", sort_mode=ROM_SORT_MODES[2],
                                   favorites=favorites)
        self.assertEqual(filtered.games, (games[1],))

    def test_equal_names_have_deterministic_tie_breaks(self):
        games = (Path("b/Quest.gba"), Path("A/quest.gba"), Path("a/Quest.gba"))
        forward = select_rom_page(games, sort_mode=ROM_SORT_MODES[0])
        self.assertEqual(forward.games, select_rom_page(
            games[::-1], sort_mode=ROM_SORT_MODES[0]).games)
        self.assertEqual(select_rom_page(games, sort_mode=ROM_SORT_MODES[1]).games,
                         forward.games[::-1])

    def test_legacy_order_and_empty_or_invalid_mode(self):
        games = (Path("Z.gba"), Path("A.gba"))
        for mode in (None, "unknown"):
            self.assertEqual(select_rom_page(games, sort_mode=mode).games, games)
        page = select_rom_page(games, "missing", 99, sort_mode=ROM_SORT_MODES[0])
        self.assertEqual((page.games, page.total, page.index, page.pages), ((), 0, 0, 1))

    def test_sort_does_not_touch_filesystem(self):
        games = (Path("unknown/Z.gba"), Path("unknown/A.gba"))
        with patch.object(Path, "stat", side_effect=AssertionError("stat")), \
                patch.object(Path, "open", side_effect=AssertionError("open")):
            result = select_rom_page(games, sort_mode=ROM_SORT_MODES[0])
        self.assertEqual(result.games, games[::-1])

    def test_capped_discovery_is_independent_of_walk_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ["Z.gba", "B.gba", "A.gba", "ignored.txt"]
            for name in names:
                (root / name).touch()
            with patch("anything_plays.rom_library.MAX_GAMES", 2):
                for order in (names, list(reversed(names))):
                    with patch("anything_plays.rom_library.os.walk",
                               return_value=iter([(directory, [], order)])):
                        self.assertEqual(scan_rom_directory(root, (".gba",)),
                                         [root / "A.gba", root / "B.gba"])

    def test_cancelled_scan_returns_no_partial_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("A.gba", "B.gba"):
                (root / name).touch()
            cancelled = Mock(side_effect=[False, False, True])
            self.assertEqual(scan_rom_directory(root, (".gba",), cancelled), [])


class RomSortIntegrationTests(unittest.TestCase):
    def test_sort_change_resets_page_and_retires_previous_callback(self):
        from anything_plays.ui_library import LibraryMixin
        pending = []
        app = SimpleNamespace(
            _rom_results_ready=True, _closing=False, _rom_page_index=3,
            _rom_render_generation=10, _rom_scan_generation=7,
            root=SimpleNamespace(after=lambda _delay, callback: pending.append(callback)),
            _update_rom_page_buttons=Mock(), library_summary=Mock(),
            _render_library_page=Mock(),
        )
        app._clear_library_tiles = lambda: setattr(
            app, "_rom_render_generation", app._rom_render_generation + 1)
        LibraryMixin.on_rom_search_changed(app)
        LibraryMixin.on_rom_search_changed(app)
        self.assertEqual(app._rom_page_index, 0)
        pending[0]()
        app._render_library_page.assert_not_called()
        pending[1]()
        app._render_library_page.assert_called_once_with(0)


if __name__ == "__main__":
    unittest.main()
