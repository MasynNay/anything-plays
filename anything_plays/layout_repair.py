"""Detached, deterministic conflict-repair proposals for the layout inspector.

Preserve mapping, disabled geometry, order, secondary-sharing mode and all
other portable controls. This is a preview, never an automatic repair.
"""
import copy
from dataclasses import dataclass

from anything_plays.control_playground import ControlPlayground
from anything_plays.layout_audit import audit_layout
from anything_plays.system_profiles import _grid_cells


@dataclass(frozen=True)
class LayoutProposal:
    color: int
    shared: bool
    changed: tuple
    before: tuple
    after: tuple
    proposed: ControlPlayground


def propose_grid_repair(model,color=0):
    """Reflow enabled zones only if positive-area conflicts are present.

    A shared geometry must consider the union of enabled zones for both
    objects, even if each color's own layout is clear. Independent secondary
    geometry never includes Shuffle. Missing mappings stay missing.
    """
    original=audit_layout(model,color)
    shared=not model.separate_geometry
    affected=(0,1) if shared and model.secondary_enabled else (color,)
    before=tuple(audit_layout(model,i) for i in affected)
    profile=copy.deepcopy(model.profile)
    key="zones2" if color==1 and not shared else "zones"
    geometry=profile[key]
    enabled={row.name for audit in before for row in audit.rows if row.enabled}
    names=tuple(name for name in geometry if name in enabled)
    # Cross-color overlaps only matter when at least one color has an
    # actual first-hit conflict; otherwise preserve intentional shared
    # regions used by disjoint per-color mappings.
    if any(audit.overlap>0 for audit in before) and names:
        cols,rows,positions=_grid_cells(len(names))
        for name,(column,row) in zip(names,positions):
            geometry[name]=[column/cols,row/rows,(column+1)/cols,(row+1)/rows]
    changed=tuple(name for name in geometry if geometry[name]!=model.profile[key][name])
    proposed=ControlPlayground(model.system,profile,embedded=model.embedded)
    after=tuple(audit_layout(proposed,i) for i in affected)
    for a,b in zip(before,after):
        if not set(a.available_actions).issubset(b.available_actions):
            raise ValueError("Proposed grid would remove a reachable action.")
        if b.overlap>a.overlap+1e-12:
            raise ValueError("Proposed grid would increase overlap.")
    return LayoutProposal(color,shared,changed,before,after,proposed)


def routing_signature(model):
    """Include rectangle ordering, which matters for first-hit routing."""
    return (model.system, model.embedded, copy.deepcopy(model.profile),
            tuple(model.profile["zones"]),
            tuple(model.profile.get("zones2", {})))


def prepare_repair_profile(system, current, current_model, baseline, color):
    """Recompute a reviewed proposal on current routing, preserving all other settings."""
    from anything_plays.portable_profiles import make_bundle
    if routing_signature(current_model) != baseline or system != current_model.system:
        raise ValueError("Layout or routing changed; reopen the playground.")
    proposal=propose_grid_repair(current_model,color)
    if not proposal.changed:
        raise ValueError("No layout repair is needed.")
    key="zones2" if color==1 and current_model.separate_geometry else "zones"
    portable=make_bundle(system,current)["profile"]
    portable[key]=copy.deepcopy(proposal.proposed.profile[key])
    return portable
