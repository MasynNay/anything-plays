"""Repeatable synthetic position sequences, independent of the live app.

The lab compares candidate and confirmed *camera observations*. It never
claims detection accuracy, emulator latency, or physical hardware approval.
"""
from dataclasses import dataclass

from anything_plays.control_playground import ControlPlayground
from anything_plays.system_profiles import DISABLED_MAPPING
from anything_plays.tracking import zone_at

SCENARIOS = (
    ("brief", "Brief appearance"),
    ("hold_loss", "Sustained target and loss"),
    ("intermittent", "Intermittent visibility"),
    ("two_colors", "Two targets, then overlap"),
)
MAX_OBSERVATIONS = 24


@dataclass(frozen=True)
class ScenarioRow:
    phase: str
    positions: tuple
    raw: tuple
    confirmed: tuple
    suppressed: int
    shuffle_seen: bool
    secondary_blocked: bool


@dataclass(frozen=True)
class ScenarioResult:
    frames: int
    rows: tuple
    candidate_observations: int
    confirmed_observations: int
    delayed_button_observations: int
    suppressed_detections: int
    release_violations: int


def _choose_target(model, color, *, avoid=None):
    """Find a point that genuinely enters an enabled, non-Shuffle zone.

    Layouts may overlap or intentionally have no enabled zones. A bounded
    interior grid uses the same first-hit rule as live tracking. Prefer A
    for recognizable results; never invent an action for a disabled layout.
    """
    zones, mapping = model.geometry(color), model.mapping(color)
    names = sorted(zones, key=lambda name: name != ("A" if color == 0 else "B"))
    for name in names:
        if name == "Shuffle" or mapping.get(name, name) == DISABLED_MAPPING:
            continue
        l,t,r,b = zones[name]
        for fy in (.5,.25,.75):
            for fx in (.5,.25,.75):
                point = (l+(r-l)*fx, t+(b-t)*fy)
                if avoid is not None and (point[0]-avoid[0])**2+(point[1]-avoid[1])**2 < .01:
                    continue
                center = tuple(int(v*1000) for v in point)
                if zone_at(center,(1000,1000),zones,mapping,
                           model.profile.get("shuffle_enabled",True)
                           and not (color==1 and model.separate_geometry)) == name:
                    return point
    return None


def scenario_sequence(model, scenario):
    if scenario not in dict(SCENARIOS):
        raise ValueError("Unknown synthetic scenario.")
    primary = _choose_target(model, 0)
    if primary is None:
        raise ValueError("No usable primary zone found for this layout.")
    off = (None,None)
    one = (primary,None)
    if scenario == "brief":
        return (("Idle",off),("Brief appearance",one),("Lost",off),("Idle",off))
    if scenario == "hold_loss":
        return (("Idle",off),) + (("Sustained",one),)*6 + (("Lost",off),)*2
    if scenario == "intermittent":
        return (("Idle",off),) + (("Visible",one),("Lost",off))*4 + (("Recovered",one),)*6 + (("Lost",off),)
    if not model.secondary_enabled:
        raise ValueError("Enable the secondary object before comparing two colors.")
    secondary = _choose_target(model, 1, avoid=primary)
    if secondary is None:
        raise ValueError("No distinct usable secondary zone found for this layout.")
    both = (primary,secondary)
    overlap = (primary,primary)
    return (("Idle",off),) + (("Separated",both),)*6 + (("Overlap",overlap),)*2 + (("Separated again",both),)*6 + (("Lost",off),)*2


def run_scenario(model, scenario, frames, *, guard=None):
    """Run a fresh detached simulation; the supplied model is never advanced."""
    if type(frames) is not int or not 1 <= frames <= 5:
        raise ValueError("Confirmation must be 1–5 observations.")
    if guard is not None and type(guard) is not bool:
        raise ValueError("Overlap guard must be enabled or disabled.")
    profile = dict(model.profile, press_confirmation_frames=frames)
    if guard is not None:
        profile["cross_color_guard"] = guard
    fresh = ControlPlayground(model.system, profile, embedded=model.embedded)
    sequence = scenario_sequence(fresh, scenario)
    if len(sequence) > MAX_OBSERVATIONS:
        raise ValueError("Synthetic scenario exceeds its bound.")
    rows = []
    candidate = confirmed = delayed = suppressed = violations = 0
    for phase, positions in sequence:
        result = fresh.step(*positions)
        for raw, accepted in zip(result.raw,result.confirmed):
            candidate += len(raw)
            confirmed += len(accepted)
            delayed += len(set(raw)-set(accepted))
            violations += len(set(accepted)-set(raw))
        suppressed += result.suppressed
        rows.append(ScenarioRow(phase,positions,result.raw,result.confirmed,
                                result.suppressed,result.shuffle_seen,result.secondary_blocked))
    return ScenarioResult(frames,tuple(rows),candidate,confirmed,delayed,suppressed,violations)
