"""Synthetic camera-zone and press-confirmation playground.

This is an isolated one-target-per-color position model, not camera color
recognition or emulation. It never dispatches any input or writes settings.
"""
from dataclasses import dataclass
import math

import numpy as np

from anything_plays.libretro_input import TWO_PLAYER_SYSTEMS
from anything_plays.portable_profiles import sanitize_profile
from anything_plays.press_confirmation import PressConfirmation, confirmed_frame_count
from anything_plays.system_profiles import DISABLED_MAPPING
from anything_plays.tracking import zone_at, suppress_cross_color_overlap

_SIZE = 1000
_FIELDS = ("zones", "mapping", "zones2", "mapping2", "color2_enabled",
           "color2_player", "shuffle_enabled", "cross_color_guard",
           "press_confirmation_frames", "camera_input_mode")


def _synthetic_target(point):
    if point is None:
        return []
    if (not isinstance(point, (tuple, list)) or len(point) != 2
            or any(type(v) not in (int, float) or not math.isfinite(v)
                   or not 0 <= v < 1 for v in point)):
        raise ValueError("Place the synthetic target inside the playground.")
    x, y = (int(v * _SIZE) for v in point)
    # Fixed-size synthetic shapes allow an illustration of the real overlap
    # heuristic. They do not model a user's actual camera/object geometry.
    r = 18
    contour = np.array([[[x-r,y-r]],[[x+r,y-r]],
                        [[x+r,y+r]],[[x-r,y+r]]], dtype=np.int32)
    return [((x, y), contour)]


@dataclass(frozen=True)
class Observation:
    zones: tuple
    raw: tuple
    confirmed: tuple
    suppressed: int
    shuffle_seen: bool
    secondary_blocked: bool


class ControlPlayground:
    """Independent copy of the current routing configuration and gate."""

    def __init__(self, system, settings, *, embedded=True):
        self.system = system
        self.profile = sanitize_profile(
            system, {k: settings[k] for k in _FIELDS if k in settings}
        )
        self.embedded = embedded is True
        self.frames = confirmed_frame_count(self.profile.get("press_confirmation_frames"))
        self.gate = PressConfirmation()
        self._shuffle_latched = False

    @property
    def secondary_enabled(self):
        return self.profile.get("color2_enabled") is True

    @property
    def separate_geometry(self):
        return "zones2" in self.profile

    def geometry(self, color):
        if color == 1 and self.separate_geometry:
            return self.profile["zones2"]
        return self.profile["zones"]

    def mapping(self, color):
        if color == 1:
            return self.profile.get("mapping2", self.profile["mapping"])
        return self.profile["mapping"]

    def step(self, primary=None, secondary=None):
        one = _synthetic_target(primary)
        two = _synthetic_target(secondary) if self.secondary_enabled else []
        suppressed = 0
        if self.profile.get("cross_color_guard") is True and one and two:
            one, two, suppressed = suppress_cross_color_overlap(one, two)
        requested = self.profile.get("color2_player") == "Player 2"
        secondary_blocked = (
            self.secondary_enabled and requested
            and (self.system not in TWO_PLAYER_SYSTEMS or not self.embedded)
        )
        raw = {0: set(), 1: set()}
        hits = [None, None]
        shuffle = False
        for color, targets in enumerate((one, two)):
            if not targets:
                continue
            zones, mapping = self.geometry(color), self.mapping(color)
            separate = color == 1 and self.separate_geometry
            allow_shuffle = self.profile.get("shuffle_enabled", True) and not separate
            hit = zone_at(targets[0][0], (_SIZE, _SIZE), zones, mapping, allow_shuffle)
            hits[color] = hit
            if hit == "Shuffle":
                shuffle = True
            elif hit is not None and not (color == 1 and secondary_blocked):
                action = mapping.get(hit, hit)
                if action != DISABLED_MAPPING:
                    raw[1 if color == 1 and requested else 0].add(action)
        # Preview never shuffles layouts or emits input. Mark the observation
        # explicitly; if stabilization is enabled, discard pre-shuffle hits
        # just like the live pipeline when it changes geometry.
        if shuffle and not self._shuffle_latched and self.frames > 1:
            self.gate = PressConfirmation()
            confirmed = {0: set(), 1: set()}
        else:
            confirmed = self.gate.update(raw, self.frames, "synthetic")
        self._shuffle_latched = shuffle
        return Observation(
            tuple(hits),
            tuple(tuple(sorted(raw[i])) for i in (0, 1)),
            tuple(tuple(sorted(confirmed[i])) for i in (0, 1)),
            suppressed, shuffle, secondary_blocked,
        )

    def reset(self):
        self.gate = PressConfirmation()
        self._shuffle_latched = False
        return self.step()
