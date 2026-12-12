"""Collection health is a local, non-destructive audit of discovered metadata."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from anything_plays.rom_collection_health import inspect_collection, title_key


def inspect(games, favorites=()):
    ids = {game: str(index) for index, game in enumerate(games)}
    return inspect_collection(games, ids, favorites)


class CollectionHealthTests(unittest.TestCase):
    def test_normalization_is_unicode_case_and_separator_aware(self):
        self.assertEqual(title_key("  Ｚelda--QUEST_2 "), "zelda quest 2")
        self.assertNotEqual(title_key("Zelda 2"), title_key("Zelda 3"))

    def test_duplicate_title_groups_have_distinct_paths(self):
        games = tuple(map(Path, ("one/Zelda-Quest.gba", "two/ZELDA_QUEST.GBA",
                                 "three/Zelda Quest 2.gba", "four/Mario.gb")))
        report = inspect(games, {"0", "2", "outside"})
        self.assertEqual(report.total, 4)
        self.assertEqual(report.favorite_count, 2)
        self.assertEqual(report.favorites_outside_scan, 1)
        self.assertEqual(report.extensions, ((".gb", 1), (".gba", 3)))
        self.assertEqual(report.similar_game_count, 2)
        self.assertEqual(report.similar_titles[0].key, "zelda quest")
        self.assertEqual(set(report.similar_titles[0].games), set(games[:2]))

    def test_empty_scan_preserves_outside_favorites_count(self):
        report = inspect((), {"a", "b"})
        self.assertEqual((report.total, report.favorite_count,
                          report.favorites_outside_scan), (0, 0, 2))
        self.assertEqual(report.similar_titles, ())
        self.assertFalse(report.at_game_limit)

    def test_repeated_path_is_not_a_duplicate_game(self):
        game = Path("a/game.gba")
        report = inspect_collection((game, game), {game: "x"}, {"x"})
        self.assertEqual(report.total, 1)
        self.assertEqual(report.favorite_count, 1)
        self.assertEqual(report.similar_game_count, 0)

    def test_deterministic_groups_and_members(self):
        games = tuple(map(Path, ("b/Z.gba", "a/A.gba", "a/Z.gba", "b/A.gba")))
        first = inspect(games)
        second = inspect(games[::-1])
        self.assertEqual(first.similar_titles, second.similar_titles)
        self.assertEqual([g.key for g in first.similar_titles], ["a", "z"])

    def test_limit_is_explicit_and_oversize_rejected(self):
        games = tuple(Path(f"g{i}/Game.gba") for i in range(2000))
        report = inspect(games)
        self.assertTrue(report.at_game_limit)
        self.assertEqual(report.similar_game_count, 2000)
        with self.assertRaises(ValueError):
            inspect(games + (Path("extra.gba"),))

    def test_no_filesystem_reads_or_writes(self):
        games = (Path("a/game.gba"), Path("b/game.gba"))
        with patch.object(Path, "stat", side_effect=AssertionError("stat")), \
                patch.object(Path, "open", side_effect=AssertionError("open")), \
                patch.object(Path, "unlink", side_effect=AssertionError("unlink")):
            report = inspect(games)
        self.assertEqual(report.similar_game_count, 2)


class CollectionHealthTkTests(unittest.TestCase):
    def test_real_window_displays_groups_and_closes(self):
        from anything_plays.ui_rom_collection_health import show_collection_health
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        self.addCleanup(root.destroy)
        root.withdraw()
        games = (Path("a/Game.gba"), Path("b/Game.gba"))
        window = show_collection_health(root, games, dict(zip(games, ("a", "b"))), {"a", "missing"})
        root.update_idletasks()

        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        widgets = list(descendants(window))
        tree = next(w for w in widgets if isinstance(w, ttk.Treeview))
        groups = tree.get_children()
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(tree.get_children(groups[0])), 2)
        labels = " ".join(str(w.cget("text")) for w in widgets if isinstance(w, ttk.Label))
        self.assertIn("1 saved favorites outside this scan", labels)
        self.assertIn("do not prove duplicate game contents", labels)
        close = next(w for w in widgets if isinstance(w, ttk.Button) and w.cget("text") == "Close")
        close.invoke()
        self.assertFalse(window.winfo_exists())


if __name__ == "__main__":
    unittest.main()
