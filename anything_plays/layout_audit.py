"""Analytic, bounded audit of normalized rectangle routing.

Partition at every enabled rectangle edge. Within each open cell, membership
and first-hit precedence cannot change. This measures continuous area, not
discrete camera pixels, detector accuracy, physical reach or game latency.
Boundary-only contacts have zero area and are intentionally not conflicts.
"""
from dataclasses import dataclass
from math import fsum

from anything_plays.libretro_input import TWO_PLAYER_SYSTEMS
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, DISABLED_MAPPING


@dataclass(frozen=True)
class ZoneCoverage:
    name: str
    action: str
    nominal: float
    reachable: float
    blocked_by: tuple
    overlaps: tuple
    enabled: bool

    @property
    def shadowed(self):
        return self.enabled and self.reachable == 0

    @property
    def retained_fraction(self):
        return self.reachable / self.nominal if self.enabled and self.nominal else 0.0


@dataclass(frozen=True)
class CoverageCell:
    rectangle: tuple
    winner: str
    count: int


@dataclass(frozen=True)
class CoverageAudit:
    color: int
    port: int
    port_blocked: bool
    rows: tuple
    cells: tuple
    covered: float
    overlap: float
    available_actions: tuple
    absent_actions: tuple


def audit_layout(model, color=0):
    """Analyze the detached validated playground profile, in actual hit order.

    No live camera, frame data, native input or settings writes. At most 16
    rectangles, 34 edges per axis, and 1089 cells per color.
    """
    if type(color) is not int or color not in (0, 1):
        raise ValueError("Select a valid object color.")
    if color == 1 and not model.secondary_enabled:
        raise ValueError("Enable the secondary object to inspect its layout.")
    geometry = model.geometry(color)
    mapping = model.mapping(color)
    allow_shuffle = model.profile.get("shuffle_enabled", True) and not (
        color == 1 and model.separate_geometry)
    actions = {name: mapping.get(name, name) for name in geometry}
    enabled = {
        name: tuple(rect) for name, rect in geometry.items()
        if (allow_shuffle if name == "Shuffle" else actions[name] != DISABLED_MAPPING)
    }
    xs = sorted({0.0, 1.0, *(v for r in enabled.values() for v in (r[0],r[2]))})
    ys = sorted({0.0, 1.0, *(v for r in enabled.values() for v in (r[1],r[3]))})
    winners = {name: [] for name in enabled}
    blockers = {name: set() for name in enabled}
    overlaps = {name: set() for name in enabled}
    cells, covered, conflicts = [], [], []
    for left,right in zip(xs,xs[1:]):
        for top,bottom in zip(ys,ys[1:]):
            # Full-cell containment avoids midpoint rounding for extremely
            # narrow but valid floating-point rectangles.
            hits = [name for name,(l,t,r,b) in enabled.items()
                    if l <= left and right <= r and t <= top and bottom <= b]
            if not hits:
                continue
            area = (right-left)*(bottom-top)
            winner = hits[0]
            winners[winner].append(area)
            covered.append(area)
            cells.append(CoverageCell((left,top,right,bottom),winner,len(hits)))
            if len(hits)>1:
                conflicts.append(area)
                for name in hits:
                    overlaps[name].update(other for other in hits if other != name)
                for loser in hits[1:]:
                    blockers[loser].add(winner)
    rows = []
    for name,(l,t,r,b) in geometry.items():
        nominal = (r-l)*(b-t)
        reachable = min(nominal,fsum(winners.get(name,())))
        rows.append(ZoneCoverage(name,actions[name],nominal,reachable,
                                 tuple(sorted(blockers.get(name,()))),
                                 tuple(sorted(overlaps.get(name,()))),name in enabled))
    port = int(color == 1 and model.profile.get("color2_player") == "Player 2")
    blocked = bool(port and (model.system not in TWO_PLAYER_SYSTEMS or not model.embedded))
    available = {row.action for row in rows if row.name != "Shuffle"
                 and row.reachable > 0 and not blocked}
    buttons = BUTTONS_BY_SYSTEM[model.system]
    return CoverageAudit(color,port,blocked,tuple(rows),tuple(cells),
                         min(1.0,fsum(covered)),min(1.0,fsum(conflicts)),
                         tuple(b for b in buttons if b in available),
                         tuple(b for b in buttons if b not in available))
