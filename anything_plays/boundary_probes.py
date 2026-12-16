"""Bounded paired pixel probes across control-zone boundaries."""
from dataclasses import dataclass
from math import ceil, floor

from anything_plays.layout_probes import GRID, HOLD
from anything_plays.layout_audit import audit_layout
from anything_plays.tracking import zone_at

BOUNDARY_RECIPES = ("Boundary stress · Color 1", "Boundary stress · Color 2")
PAIRS_PER_PAGE = 5
MAX_PAIRS = 40


@dataclass(frozen=True)
class BoundaryPlan:
    color: int
    points: tuple
    missing: tuple
    blocked: tuple
    omitted: int = 0
    kind: str = "boundary"

    @property
    def pages(self):
        return (len(self.points) + PAIRS_PER_PAGE - 1) // PAIRS_PER_PAGE

    def sequence(self, page):
        if type(page) is not int or not 1 <= page <= self.pages:
            raise ValueError("Select an available boundary page.")
        start = (page-1)*PAIRS_PER_PAGE
        rows = [("Idle", (None, None))]
        for index, pair in enumerate(self.points[start:start+PAIRS_PER_PAGE], start+1):
            for point in pair:
                positions = (point,None) if self.color == 0 else (None,point)
                # One phase per pair so report counts a crossing once.
                rows.extend([(f"Probe {index}",positions)]*HOLD)
            rows.append(("Release",(None,None)))
        return tuple(rows)


def _edge_pixels(rectangle):
    l,t,r,b = rectangle
    x = min(GRID-1, max(0, round((l+r)*GRID/2)))
    y = min(GRID-1, max(0, round((t+b)*GRID/2)))
    left, right = ceil(l*GRID), floor(r*GRID)
    top, bottom = ceil(t*GRID), floor(b*GRID)
    return (
        ("left", ((left-1,y),(left,y))),
        ("right", ((right,y),(right+1,y))),
        ("top", ((x,top-1),(x,top))),
        ("bottom", ((x,bottom),(x,bottom+1))),
    )


def plan_boundaries(left, right, color):
    """Test actual first-hit changes at edge midpoints; not exhaustive.

    Equal pairs are deduplicated, then evenly sampled across the sorted
    union if necessary. No Shuffle transitions are intentionally targeted.
    """
    if type(color) is not int or color not in (0,1):
        raise ValueError("Select a valid object color.")
    if left.system != right.system or left.embedded != right.embedded:
        raise ValueError("Compare layouts for the same console and backend.")
    pairs, missing, blocked = set(), [], []
    for side, model in zip("AB",(left,right)):
        if color == 1 and not model.secondary_enabled:
            blocked.append(f"{side}: secondary disabled")
            continue
        audit = audit_layout(model,color)
        if audit.port_blocked:
            blocked.append(f"{side}: player port unsupported")
            continue
        zones, mapping = model.geometry(color), model.mapping(color)
        shuffle = model.profile.get("shuffle_enabled",True) and not (
            color == 1 and model.separate_geometry)
        for row in audit.rows:
            if not row.enabled or row.name == "Shuffle":
                continue
            for edge, pair in _edge_pixels(zones[row.name]):
                if not all(0 <= v < GRID for point in pair for v in point):
                    missing.append(f"{side}: {row.name} {edge}")
                    continue
                hits = tuple(zone_at(point,(GRID,GRID),zones,mapping,shuffle) for point in pair)
                if hits[0] == hits[1] or row.name not in hits or "Shuffle" in hits:
                    missing.append(f"{side}: {row.name} {edge}")
                    continue
                pairs.add(tuple(tuple((v+.25)/GRID for v in point) for point in pair))
    ordered = tuple(sorted(pairs))
    omitted = max(0,len(ordered)-MAX_PAIRS)
    if omitted:
        ordered = tuple(ordered[i*(len(ordered)-1)//(MAX_PAIRS-1)] for i in range(MAX_PAIRS))
    return BoundaryPlan(color,ordered,tuple(missing),tuple(blocked),omitted)
