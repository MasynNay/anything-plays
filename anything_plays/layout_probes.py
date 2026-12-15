"""Layout-aware, bounded synthetic probes shared across both profiles."""
from dataclasses import dataclass
from math import floor, ceil

from anything_plays.layout_audit import audit_layout
from anything_plays.tracking import zone_at

PROBE_RECIPES = ("Layout probes · Color 1", "Layout probes · Color 2")
PROBES_PER_PAGE = 10
GRID = 1000
HOLD = 5


@dataclass(frozen=True)
class ProbePlan:
    color: int
    points: tuple
    missing: tuple
    blocked: tuple

    @property
    def pages(self):
        return (len(self.points) + PROBES_PER_PAGE - 1) // PROBES_PER_PAGE

    def sequence(self, page):
        if type(page) is not int or not 1 <= page <= self.pages:
            raise ValueError("Select an available probe page.")
        start = (page-1) * PROBES_PER_PAGE
        rows = [("Idle", (None, None))]
        for index, point in enumerate(self.points[start:start+PROBES_PER_PAGE], start+1):
            positions = (point, None) if self.color == 0 else (None, point)
            rows.extend([(f"Probe {index}", positions)] * HOLD)
            rows.append(("Release", (None, None)))
        return tuple(rows)


def _interior_pixel(low, high):
    """Pick an integer camera coordinate strictly inside an audit cell."""
    first = max(0, floor(low * GRID) + 1)
    last = min(GRID-1, ceil(high * GRID) - 1)
    if first > last:
        return None
    return (first + last) // 2


def _witness(model, color, name, cells):
    zones, mapping = model.geometry(color), model.mapping(color)
    shuffle = model.profile.get("shuffle_enabled", True) and not (
        color == 1 and model.separate_geometry)
    # Prefer larger cells; verify the actual inclusive integer hit rule.
    ordered = sorted(cells, key=lambda c: (-(c.rectangle[2]-c.rectangle[0]) *
                                           (c.rectangle[3]-c.rectangle[1]), c.rectangle))
    for cell in ordered:
        l, t, r, b = cell.rectangle
        x, y = _interior_pixel(l, r), _interior_pixel(t, b)
        if x is None or y is None:
            continue
        if zone_at((x,y), (GRID,GRID), zones, mapping, shuffle) == name:
            # Offset within this pixel to avoid binary floating rounding
            # moving the synthetic int(point * GRID) into the previous pixel.
            return ((x+.25)/GRID, (y+.25)/GRID)
    return None


def plan_probes(left, right, color):
    """Union of both profiles' zone witnesses, sorted independently of side.

    Missing entries distinguish bounded sampling failure from impossibility.
    No Shuffle action is intentionally targeted. No live model is advanced.
    """
    if type(color) is not int or color not in (0,1):
        raise ValueError("Select a valid object color.")
    if left.system != right.system or left.embedded != right.embedded:
        raise ValueError("Compare layouts for the same console and backend.")
    points, missing, blocked = set(), [], []
    for side, model in zip("AB", (left, right)):
        if color == 1 and not model.secondary_enabled:
            blocked.append(f"{side}: secondary disabled")
            continue
        audit = audit_layout(model, color)
        if audit.port_blocked:
            blocked.append(f"{side}: player port unsupported")
            continue
        for row in audit.rows:
            if not row.enabled or row.name == "Shuffle":
                continue
            cells = [cell for cell in audit.cells if cell.winner == row.name]
            point = _witness(model, color, row.name, cells)
            if point is None:
                missing.append(f"{side}: {row.name}")
            else:
                points.add(point)
    return ProbePlan(color, tuple(sorted(points)), tuple(missing), tuple(blocked))
