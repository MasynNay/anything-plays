"""Opt-in, local, constant-memory explanation of camera routing decisions.

No images, coordinates, timestamps, ROM/device paths or native input writes.
Eligible means passed the routing/confirmation stage, NOT delivered by a
native core or a classic pulse cooldown.
"""
from dataclasses import dataclass

from anything_plays.system_profiles import BUTTONS_BY_SYSTEM

MAX_COUNT = 2**31-1


@dataclass(frozen=True)
class TrackingObservation:
    source: str
    armed: bool
    system: str
    primary: int
    secondary: int
    suppressed: int
    outside: int
    candidates: tuple
    eligible: tuple
    pending: int
    confirmation: int
    shuffle: bool
    secondary_blocked: bool
    pulse: bool


class TrackingInspector:
    """One latest observation and aggregate counters; Tk-thread owned."""

    def __init__(self):
        self.epoch = 0
        self.clear()

    def clear(self):
        self.epoch += 1
        self.latest = None
        self.observations = 0
        self.no_targets = 0
        self.suppressed = 0
        self.outside = 0
        self.pending = 0

    def record(self, epoch, *, system, source, armed, primary, secondary,
               suppressed, outside, candidates, eligible, confirmation,
               shuffle, secondary_blocked, pulse):
        if epoch != self.epoch:
            return False
        if (system not in BUTTONS_BY_SYSTEM or source not in ("camera", "preview")
                or any(type(v) is not bool for v in
                       (armed,shuffle,secondary_blocked,pulse))
                or any(type(v) is not int or not 0 <= v <= 32 for v in
                       (primary,secondary,suppressed,outside))
                or primary > 16 or secondary > 16
                or suppressed + outside > primary + secondary
                or type(confirmation) is not int or not 1 <= confirmation <= 5):
            raise ValueError("Invalid tracking observation.")
        allowed = BUTTONS_BY_SYSTEM[system]
        def buttons(value):
            if type(value) is not tuple or len(value)!=2:
                raise ValueError("Invalid routing ports.")
            if any(type(port) is not tuple or len(port)>len(allowed)
                   or any(type(b) is not str or b not in allowed for b in port)
                   or len(set(port))!=len(port) for port in value):
                raise ValueError("Invalid routing buttons.")
            return tuple(tuple(b for b in allowed if b in port) for port in value)
        raw = buttons(candidates)
        accepted = buttons(eligible)
        if any(not set(b).issubset(a) for a,b in zip(raw,accepted)):
            raise ValueError("Invalid confirmed routing.")
        if not armed:
            accepted = ((),())
        pending = sum(len(set(a)-set(b)) for a,b in zip(raw,accepted)) if armed else 0
        sample=TrackingObservation(source,armed,system,primary,secondary,
                  suppressed,outside,raw,accepted,pending,confirmation,
                  shuffle,secondary_blocked,pulse)
        self.latest=sample
        for attr,delta in (
            ("observations",1),("no_targets",int(primary+secondary==0)),
            ("suppressed",suppressed),("outside",outside),("pending",pending)):
            setattr(self,attr,min(MAX_COUNT,getattr(self,attr)+delta))
        return True


def clear_tracking_inspector(app):
    """Invalidate late observations on Stop without invoking extension hooks."""
    probe=getattr(app,"_tracking_inspector",None)
    if type(probe) is TrackingInspector:
        try:
            probe.clear()
        except Exception:
            # An optional diagnostic cannot interfere with native release.
            app._tracking_inspector=None
