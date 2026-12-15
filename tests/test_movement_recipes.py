"""Custom recipes are validated and replayed without modifying live state."""
import unittest
from anything_plays.movement_recipes import EXAMPLE, MAX_STEPS, MAX_RECIPE_CHARS, parse_recipe


class MovementRecipeTests(unittest.TestCase):
    def test_example_has_two_targets_and_final_release(self):
        rows = parse_recipe(EXAMPLE)
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0][1], (None, None))
        self.assertEqual(rows[-1][1], (None, None))
        self.assertEqual(rows[6][1], ((.5, .5), (.5, .5)))

    def test_expansion_is_immutable_and_repeatable(self):
        text = "0,0 | - | 3\n\n- | 0.99,0.25 | 2"
        result = parse_recipe(text)
        self.assertEqual(result, parse_recipe(text))
        self.assertEqual(result, (("Step 1", ((0., 0.), None)),)*3 +
                         (("Step 3", (None, (.99, .25))),)*2)

    def test_exact_bound(self):
        self.assertEqual(len(parse_recipe("-|-|64")), MAX_STEPS)
        for text in ("-|-|65", "-|-|63\n-|-|2", "-|-|99999999999"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_recipe(text)

    def test_bad_coordinates_and_counts(self):
        for text in ("nan,0|-|1", "inf,0|-|1", "-.1,0|-|1", "1,0|-|1",
                     "0|-|1", "0,0,0|-|1", "-|-|0", "-|-|-1", "-|-|1.5",
                     "-|-|１", "-|-|+1", "-|-", "-|-|1|extra"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_recipe(text)

    def test_blank_or_oversized_input_rejected(self):
        for text in ("", "   \n", " " * (MAX_RECIPE_CHARS+1), None):
            with self.subTest(text=type(text)), self.assertRaises(ValueError):
                parse_recipe(text)

    def test_error_uses_line_number_not_pasted_content(self):
        with self.assertRaises(ValueError) as caught:
            parse_recipe("-|-|1\nprivate string|-|1")
        self.assertIn("line 2", str(caught.exception))
        self.assertNotIn("private string", str(caught.exception))


class MovementBoardTests(unittest.TestCase):
    def test_canvas_positions_are_normalized_without_rounding_to_edge(self):
        from anything_plays.movement_recipes import board_position
        self.assertEqual(board_position(25, 50, 100, 100), (.25, .5))
        self.assertLess(board_position(9999, 9999, 10000, 10000)[0], 1.)
        for args in ((100, 0, 100, 100), (-1, 0, 100, 100),
                     (0, 0, 0, 1), (True, 0, 100, 100)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                board_position(*args)

    def test_append_roundtrip_and_idle(self):
        from anything_plays.movement_recipes import append_observation
        text = append_observation("", (.125, .75), None, 5)
        text = append_observation(text, None, (.99999, 0), 2)
        text = append_observation(text, None, None, 1)
        rows = parse_recipe(text)
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0][1], ((.125, .75), None))
        self.assertEqual(rows[5][1], (None, (.99999, 0.)))
        self.assertEqual(rows[-1][1], (None, None))

    def test_append_rejects_invalid_existing_draft_and_overflow(self):
        from anything_plays.movement_recipes import append_observation
        for text, point, count in (("-|-|64", None, 1), ("bad", None, 1),
                                   ("", (1., 0.), 1), ("", None, True),
                                   ("", (float("nan"), 0.), 1)):
            with self.subTest(text=text, point=point), self.assertRaises(ValueError):
                append_observation(text, point, None, count)

    def test_actual_board_clicks_append_and_clear(self):
        import os
        import tkinter as tk
        from tkinter import ttk
        from anything_plays.ui_movement_board import build_movement_board
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK") == "1":
                raise
            self.skipTest(f"Tk unavailable: {exc}")
        self.addCleanup(root.destroy)
        field = tk.Text(root, height=3)
        field.pack()
        message = tk.StringVar(root)
        board = build_movement_board(root, field, message)
        root.update()

        def descendants(w):
            for child in w.winfo_children():
                yield child
                yield from descendants(child)

        widgets = list(descendants(board))
        canvas = next(w for w in widgets if isinstance(w, tk.Canvas))
        buttons = {w.cget("text"): w for w in widgets if isinstance(w, ttk.Button)}
        radios = {w.cget("text"): w for w in widgets if isinstance(w, ttk.Radiobutton)}
        x, y = canvas.winfo_width()//4, canvas.winfo_height()//2
        canvas.event_generate("<Button-1>", x=x, y=y)
        radios["Color 2"].invoke()
        canvas.event_generate("<Button-1>", x=x*2, y=y)
        buttons["Append observation"].invoke()
        rows = parse_recipe(field.get("1.0", "end-1c"))
        self.assertEqual(len(rows), 5)
        self.assertIsNotNone(rows[0][1][0])
        self.assertIsNotNone(rows[0][1][1])
        buttons["Remove target"].invoke()
        buttons["Append observation"].invoke()
        rows = parse_recipe(field.get("1.0", "end-1c"))
        self.assertEqual(len(rows), 10)
        self.assertIsNone(rows[-1][1][1])
        self.assertEqual(rows[0][1][0], rows[-1][1][0])
        field.delete("1.0", "end")
        field.insert("1.0", "-|-|64")
        buttons["Append observation"].invoke()
        self.assertEqual(field.get("1.0", "end-1c"), "-|-|64")


if __name__ == "__main__":
    unittest.main()
