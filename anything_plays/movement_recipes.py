"""Bounded local synthetic movement recipes; no camera or device input."""
import math

MAX_STEPS = 64
MAX_RECIPE_CHARS = 4096
CUSTOM_RECIPE = "Custom recipe"
EXAMPLE = """- | - | 1
0.17,0.5 | - | 5
0.5,0.5 | 0.5,0.5 | 5
- | - | 1"""


def _point(text):
    text = text.strip()
    if text == "-":
        return None
    parts = text.split(",")
    if len(parts) != 2:
        raise ValueError("Each target must be x,y or -.")
    values = tuple(float(part) for part in parts)
    if any(not math.isfinite(v) or not 0 <= v < 1 for v in values):
        raise ValueError("Coordinates must be at least 0 and less than 1.")
    return values


def parse_recipe(text):
    """Expand target positions and observation counts into an immutable sequence.

    Each nonempty line is color 1 | color 2 | count. Coordinates are
    normalized positions, not pixel values or physical timing measurements.
    """
    if not isinstance(text, str) or len(text) > MAX_RECIPE_CHARS:
        raise ValueError("Recipe exceeds its text limit.")
    rows = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split("|")
        try:
            if len(parts) != 3:
                raise ValueError("Use target | target | count.")
            first, second = _point(parts[0]), _point(parts[1])
            count_text = parts[2].strip()
            if not count_text.isascii() or not count_text.isdecimal() or len(count_text) > 2:
                raise ValueError("Count must be a whole number from 1 to 64.")
            count = int(count_text)
            if not 1 <= count <= MAX_STEPS or len(rows) + count > MAX_STEPS:
                raise ValueError("Recipe must contain at most 64 total observations.")
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"Invalid recipe line {line_no}. Check positions and count (1–64).") from exc
        rows.extend([(f"Step {line_no}", (first, second))] * count)
    if not rows:
        raise ValueError("Add at least one observation.")
    return tuple(rows)
