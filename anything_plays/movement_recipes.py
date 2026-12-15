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


def board_position(x, y, width, height):
    """Convert a canvas click into a bounded normalized target position."""
    if any(type(v) is not int for v in (x, y, width, height)):
        raise ValueError("Invalid movement board coordinates.")
    if width < 1 or height < 1 or not (0 <= x < width and 0 <= y < height):
        raise ValueError("Click inside the movement board.")
    return (x / width, y / height)


def append_observation(text, primary, secondary, count):
    """Append one validated row without altering the original on failure."""
    if not isinstance(text, str) or len(text) > MAX_RECIPE_CHARS:
        raise ValueError("Recipe exceeds its text limit.")
    if type(count) is not int or not 1 <= count <= MAX_STEPS:
        raise ValueError("Count must be a whole number from 1 to 64.")

    def encode(point):
        if point is None:
            return "-"
        if (not isinstance(point, (tuple, list)) or len(point) != 2
                or any(type(v) not in (int, float) or not math.isfinite(v)
                       or not 0 <= v < 1 for v in point)):
            raise ValueError("Invalid target position.")
        return ",".join(repr(float(v)) for v in point)

    row = f"{encode(primary)} | {encode(secondary)} | {count}"
    result = text.rstrip() + "\n" + row if text.strip() else row
    parse_recipe(result)
    return result
