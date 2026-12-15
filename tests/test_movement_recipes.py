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


if __name__ == "__main__":
    unittest.main()
