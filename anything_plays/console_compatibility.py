"""Local discovery-only matrix of the actual embedded console routes."""
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from anything_plays.systems import SYSTEMS

STATES = ("located", "missing", "check_failed")


@dataclass(frozen=True)
class RouteObservation:
    system: str
    state: str


def resolve_embedded(system):
    # Same resolver as native gameplay, without constructing or modifying
    # the live Emulator, running a core, or selecting the live console.
    from anything_plays.gba_emulator import Emulator
    return Emulator.find_system_core(SimpleNamespace(system=system))


def inspect_routes(resolver=resolve_embedded, *, cancelled=None):
    """Inspect each known console once; return only allowlisted status rows."""
    rows = []
    for key in SYSTEMS:
        if cancelled is not None and cancelled.is_set():
            return None
        try:
            path = resolver(key)
            state = "located" if path and Path(path).is_file() else "missing"
        except Exception:
            # Neither exception messages nor native filenames are retained.
            state = "check_failed"
        rows.append(RouteObservation(key, state))
    if cancelled is not None and cancelled.is_set():
        return None
    return tuple(rows)


def safe_report(rows):
    """Fail closed on incomplete/unknown observations; never copy paths."""
    if (type(rows) is not tuple or len(rows) != len(SYSTEMS)
            or any(type(row) is not RouteObservation for row in rows)
            or tuple(row.system for row in rows) != tuple(SYSTEMS)
            or any(type(row.state) is not str or row.state not in STATES for row in rows)):
        raise ValueError("Incomplete or invalid console route observations")
    return {"format": "anything-plays-console-compatibility",
            "version": 1,
            "scope": "embedded_core_file_discovery_only",
            "console_profile_count": len(SYSTEMS),
            "located": sum(row.state == "located" for row in rows),
            "missing": sum(row.state == "missing" for row in rows),
            "check_failed": sum(row.state == "check_failed" for row in rows),
            "native_linkage_tested": False,
            "gameplay_tested": False,
            "physical_hardware_certified": False,
            "consoles": [{"console": row.system, "state": row.state} for row in rows]}
