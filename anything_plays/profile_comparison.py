"""Compare independent control profiles against the exact same synthetic positions."""
from dataclasses import dataclass

from anything_plays.control_playground import ControlPlayground
from anything_plays.movement_recipes import MAX_STEPS, parse_recipe
from anything_plays.layout_probes import PROBE_RECIPES, plan_probes
from anything_plays.boundary_probes import BOUNDARY_RECIPES, plan_boundaries

RECIPES = ("Grid sweep", "Intermittent target", "Two-target overlap")


def recipe_positions(recipe):
    """Fixed normalized positions, deliberately independent of either layout."""
    idle = ("Idle", (None, None))
    if recipe == RECIPES[0]:
        result = [idle]
        for y in (.17, .5, .83):
            for x in (.17, .5, .83):
                result.extend([("Hold", ((x, y), None))] * 5)
                result.append(("Release", (None, None)))
        return tuple(result)
    if recipe == RECIPES[1]:
        hit = ("Visible", ((.5, .5), None))
        lost = ("Lost", (None, None))
        return (idle,) + (hit, lost) * 5 + (hit,) * 5 + (lost,)
    if recipe == RECIPES[2]:
        both = ("Separated", ((.17, .5), (.83, .5)))
        overlap = ("Overlap", ((.5, .5), (.5, .5)))
        return (idle,) + (both,) * 6 + (overlap,) * 6 + (both,) * 6 + (idle,)
    raise ValueError("Unknown comparison recipe.")


@dataclass(frozen=True)
class ComparisonRow:
    phase: str
    positions: tuple
    left: object
    right: object

    @property
    def different_ports(self):
        return tuple(index for index in (0, 1)
                     if self.left.confirmed[index] != self.right.confirmed[index])


@dataclass(frozen=True)
class ProfileComparison:
    rows: tuple
    probe_plan: object = None
    probe_page: int = 1

    @property
    def different_steps(self):
        return sum(bool(row.different_ports) for row in self.rows)

    @property
    def port_differences(self):
        return tuple(sum(port in row.different_ports for row in self.rows)
                     for port in (0, 1))

    @property
    def suppressions(self):
        return (sum(row.left.suppressed for row in self.rows),
                sum(row.right.suppressed for row in self.rows))


def compare_profiles(left, right, recipe, *, custom_text=None, probe_page=1):
    """Run fresh detached models; never advance either input snapshot."""
    if left.system != right.system or left.embedded != right.embedded:
        raise ValueError("Compare layouts for the same console and backend.")
    plan = None
    if custom_text is not None:
        sequence = parse_recipe(custom_text)
    elif recipe in (*PROBE_RECIPES, *BOUNDARY_RECIPES):
        plan = (plan_probes(left, right, PROBE_RECIPES.index(recipe)) if recipe in PROBE_RECIPES
                else plan_boundaries(left, right, BOUNDARY_RECIPES.index(recipe)))
        if not plan.pages and (type(probe_page) is not int or probe_page != 1):
            raise ValueError("No additional probe pages available.")
        sequence = plan.sequence(probe_page) if plan.pages else (("Idle", (None, None)),)
    else:
        sequence = recipe_positions(recipe)
    return _compare_sequence(left, right, sequence, plan, probe_page)


def _compare_sequence(left, right, sequence, plan, probe_page):
    if len(sequence) > MAX_STEPS:
        raise ValueError("Comparison exceeds its observation bound.")
    a = ControlPlayground(left.system, left.profile, embedded=left.embedded)
    b = ControlPlayground(right.system, right.profile, embedded=right.embedded)
    return ProfileComparison(tuple(
        ComparisonRow(phase, points, a.step(*points), b.step(*points))
        for phase, points in sequence
    ), plan, probe_page)


def compare_probe_pages(left, right, color, *, boundary=False):
    """Compute one plan and run each page with independent confirmation gates."""
    if type(boundary) is not bool:
        raise ValueError("Invalid probe kind.")
    plan = plan_boundaries(left, right, color) if boundary else plan_probes(left, right, color)
    if plan.pages > 8:
        raise ValueError("Probe plan exceeds the report page limit.")
    if not plan.pages:
        return (_compare_sequence(left, right, (("Idle", (None, None)),), plan, 1),)
    return tuple(_compare_sequence(left, right, plan.sequence(page), plan, page)
                 for page in range(1, plan.pages+1))
