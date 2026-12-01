"""Sensitivity of a frozen team to declared opponent decision policies."""
from statistics import median


OPPONENT_BEHAVIOR_POLICIES = (
    "protect_cheap",
    "typed_pressure_protect",
    "revealed_matchup_protect",
    "revealed_matchup_preserve",
    "public_threat_pressure",
    "bank_then_throw",
)

BEHAVIOR_RANGE_BASIS = (
    "Low, typical and high are the minimum, median and maximum across the listed "
    "opponent policies on matched scenarios and seeds. Each value is a bound "
    "that includes unresolved outcomes. The policies have equal weight in the "
    "median. Human frequencies are unknown."
)


def opponent_behavior_range(policy_bounds, *, scale=1):
    """Bound the extrema and median without imputing unresolved outcomes."""
    return {
        label: [operation(bounds[edge] / scale for bounds in policy_bounds.values())
                for edge in (0, 1)]
        for label, operation in (("low", min), ("typical", median), ("high", max))
    }


def format_behavior_range(bounds):
    def percent(interval):
        low, high = interval
        return f"{low:.2%}" if low == high else f"{low:.2%}–{high:.2%}"

    return " / ".join(percent(bounds[label]) for label in ("low", "typical", "high"))
