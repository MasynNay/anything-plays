"""Evidence-based, read-only configuration review for a detached layout."""
from dataclasses import dataclass

from anything_plays.layout_audit import audit_layout
from anything_plays.layout_probes import plan_probes
from anything_plays.control_scenarios import run_scenario
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM


@dataclass(frozen=True)
class Finding:
    category: str
    scope: str
    evidence: str
    suggestion: str


@dataclass(frozen=True)
class ConfirmationPreview:
    frames: int
    brief_candidates: int
    brief_confirmed: int
    sustained_candidates: int
    sustained_confirmed: int
    release_violations: int


@dataclass(frozen=True)
class ConfigurationReview:
    findings: tuple
    confirmation: tuple
    current_frames: int


def review_configuration(model):
    """Inspect geometry and compare confirmation settings without modifying it.

    Missing actions and overlap may be intentional. Observations are
    synthetic, not camera accuracy, timing or hardware acceptance.
    """
    findings = []
    available = [set(), set()]
    ports = {0}
    for color in range(2 if model.secondary_enabled else 1):
        scope = f"Color {color+1}"
        audit = audit_layout(model, color)
        if audit.port_blocked:
            findings.append(Finding("Routing", scope,
                "Player 2 is unavailable for the selected console or backend.",
                "If intentional, leave it unchanged; otherwise select a supported port or backend."))
            continue
        ports.add(audit.port)
        available[audit.port].update(audit.available_actions)
        for row in audit.rows:
            if not row.enabled or row.name == "Shuffle":
                continue
            if row.shadowed:
                findings.append(Finding("Hidden zone", f"{scope} · {row.name}",
                    f"Zero positive-area first-hit coverage; earlier winners: {', '.join(row.blocked_by) or 'none'}.",
                    "Inspect the zone order and overlap in Layout inspector; consider moving or resizing it."))
            elif row.blocked_by and row.retained_fraction < .95:
                findings.append(Finding("Partial overlap", f"{scope} · {row.name}",
                    f"{row.retained_fraction:.0%} of its area wins first-hit routing.",
                    "Review overlapping zones; intentional priority can be kept."))
        plan = plan_probes(model, model, color)
        missing = tuple(dict.fromkeys(label.split(": ", 1)[1] for label in plan.missing))
        if missing:
            findings.append(Finding("Sampling limit", scope,
                f"No interior synthetic pixel witness for {len(missing)} enabled zone(s): {', '.join(missing)}.",
                "Check small or shadowed zones with Layout inspector; sampling failure is not proof of unreachable input."))
    for port in sorted(ports):
        missing = [action for action in BUTTONS_BY_SYSTEM[model.system]
                   if action not in available[port]]
        if missing:
            findings.append(Finding("Optional action coverage", f"Player {port+1}",
                "No positive-area mapped coverage across enabled colors: " + ", ".join(missing) + ".",
                "Review only actions needed by your game; unused mappings may be intentional."))
    previews = []
    for frames in range(1, 6):
        try:
            brief = run_scenario(model, "brief", frames)
            held = run_scenario(model, "hold_loss", frames)
        except ValueError:
            previews = []
            break
        previews.append(ConfirmationPreview(frames, brief.candidate_observations,
            brief.confirmed_observations, held.candidate_observations,
            held.confirmed_observations, brief.release_violations+held.release_violations))
    if not previews:
        findings.append(Finding("Preview unavailable", "Color 1",
            "No usable primary zone for the bounded confirmation scenarios.",
            "Review enabled primary zones before comparing stabilization."))
    else:
        current = previews[model.frames-1]
        findings.append(Finding("Confirmation trade-off", "Color 1",
            f"At {model.frames} observations, brief candidate/confirmed counts: "
            f"{current.brief_candidates}/{current.brief_confirmed}; sustained: "
            f"{current.sustained_candidates}/{current.sustained_confirmed}.",
            "Compare the preview rows: more confirmation can reject brief appearances but delay held actions. "
            "Choose based on real-camera testing; no universal best value."))
    return ConfigurationReview(tuple(findings), tuple(previews), model.frames)
