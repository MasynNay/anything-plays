"""Bounded aggregate reports from completed, synthetic comparison pages."""
from collections import Counter
from pathlib import Path
import json
import os

from anything_plays.trajectory_replay import action_coverage
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM

FORMAT = "anything-plays-tracking-report"
VERSION = 1
EXTENSION = ".apreport.json"
MAX_PAGES = 8
MAX_BYTES = 64 * 1024


def build_report(results, system):
    """Aggregate counts only; omit positions, filenames, preset names and profiles."""
    results = tuple(results)
    if system not in BUTTONS_BY_SYSTEM or not 1 <= len(results) <= MAX_PAGES:
        raise ValueError("Invalid diagnostic report scope.")
    plan = results[0].probe_plan
    pages = tuple(result.probe_page for result in results)
    if any(result.probe_plan != plan or not 1 <= len(result.rows) <= 64 for result in results):
        raise ValueError("Report pages must belong to one comparison plan.")
    if len(set(pages)) != len(pages):
        raise ValueError("Duplicate report pages.")
    if plan is None:
        if len(results) != 1 or pages != (1,):
            raise ValueError("A fixed recipe has only one report page.")
    elif any(type(page) is not int or not 1 <= page <= max(1, plan.pages) for page in pages):
        raise ValueError("Invalid report page.")
    allowed = set(BUTTONS_BY_SYSTEM[system])
    candidate = [Counter() for _ in range(4)]
    confirmed = [Counter() for _ in range(4)]
    for result in results:
        for index, entries in enumerate(action_coverage(result)):
            for entry in entries:
                if entry.action not in allowed:
                    raise ValueError("Unknown observed action.")
                candidate[index][entry.action] += entry.candidate
                confirmed[index][entry.action] += entry.confirmed
    counts = []
    for index in range(4):
        counts.append({"layout": "AB"[index//2], "player": index%2+1,
                       "actions": [{"action": action,
                                    "candidate": candidate[index][action],
                                    "confirmed": confirmed[index][action]}
                                   for action in sorted(candidate[index].keys() | confirmed[index].keys())]})
    probe = None
    if plan is not None:
        # Only aggregate counts of omissions: no geometry or zone labels.
        probe = {"color": plan.color+1, "total_positions": len(plan.points),
                 "sampled_positions": sum(row.phase.startswith("Probe ") and
                                          (i == 0 or row.phase != result.rows[i-1].phase)
                                          for result in results for i,row in enumerate(result.rows)),
                 "total_pages": plan.pages,
                 "no_witness_count": len(plan.missing), "unavailable_layout_count": len(plan.blocked)}
    if plan is not None and getattr(plan, "kind", "") == "boundary":
        probe["kind"] = "boundary"
        probe["omitted_crossings"] = plan.omitted
        # Compare settled confirmed outputs before and after each crossing.
        transitions = [0, 0]
        for result in results:
            for i, row in enumerate(result.rows):
                if (i > 0 and row.phase.startswith("Probe ") and
                        result.rows[i-1].phase == row.phase and
                        result.rows[i-1].positions != row.positions):
                    before = result.rows[i-1]
                    after = result.rows[min(i+4, len(result.rows)-1)]
                    for index, side in enumerate(("left", "right")):
                        transitions[index] += int(getattr(before, side).confirmed != getattr(after, side).confirmed)
        probe["confirmed_crossings"] = transitions
    return {"format": FORMAT, "version": VERSION, "system": system,
            "scope": "synthetic observations only", "pages": list(pages),
            "probe": probe, "observations": sum(len(r.rows) for r in results),
            "different_observations": sum(r.different_steps for r in results),
            "port_differences": [sum(r.port_differences[i] for r in results) for i in (0,1)],
            "suppressed": [sum(r.suppressions[i] for r in results) for i in (0,1)],
            "coverage": counts}


def export_report(path, results, system):
    """Create a new JSON report, never replace any existing file."""
    report = build_report(results, system)
    data = (json.dumps(report, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("Report exceeds its size limit.")
    target = Path(path)
    if not target.name.casefold().endswith(EXTENSION):
        raise ValueError("Choose a filename ending in .apreport.json.")
    created = False
    try:
        with target.open("xb") as stream:
            created = True
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        if created:
            try:
                target.unlink()
            except OSError:
                pass
        raise
    return report
