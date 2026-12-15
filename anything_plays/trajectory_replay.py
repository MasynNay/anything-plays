"""Detached trajectory navigation and observed per-port action coverage."""
from collections import Counter
from dataclasses import dataclass

from anything_plays.movement_recipes import MAX_STEPS


@dataclass(frozen=True)
class ActionCoverage:
    action: str
    candidate: int
    confirmed: int


def action_coverage(result):
    """Return A/P1, A/P2, B/P1, B/P2 counts; no unobserved reachability claims."""
    reports = []
    for side in ("left", "right"):
        for port in (0, 1):
            candidate, confirmed = Counter(), Counter()
            for row in result.rows:
                observation = getattr(row, side)
                candidate.update(set(observation.raw[port]))
                confirmed.update(set(observation.confirmed[port]))
            reports.append(tuple(ActionCoverage(action, candidate[action], confirmed[action])
                                 for action in sorted(candidate.keys() | confirmed.keys())))
    return tuple(reports)


class ReplayCursor:
    """Bounded cursor over precomputed observations, independent of live input."""
    def __init__(self, result):
        self.rows = tuple(result.rows)
        if not 1 <= len(self.rows) <= MAX_STEPS:
            raise ValueError("Replay requires 1–64 observations.")
        self.index = 0

    @property
    def current(self):
        return self.rows[self.index]

    @property
    def finished(self):
        return self.index == len(self.rows) - 1

    def seek(self, index):
        if type(index) is not int:
            raise ValueError("Observation index must be a whole number.")
        self.index = min(len(self.rows)-1, max(0, index))
        return self.current

    def advance(self):
        return self.seek(self.index+1)
