"""0/1 knapsack: pick the topics that earn the most marks in a fixed budget.

The problem is exactly the classic 0/1 knapsack: topics are items, study hours
are weights, expected marks are values, and the total hour budget is the
capacity. Every topic is taken whole or not at all, which is what makes the
problem hard - the fractional relaxation is solvable greedily, the 0/1 version
is not.

Two solvers are provided so they can be compared:

* :func:`solve_dp` - exact dynamic programming, `O(n * W)` time.
* :func:`greedy_by_ratio` - sort by marks per hour and take what fits,
  `O(n log n)` time, not always optimal.

:func:`brute_force` enumerates every subset and exists to prove the DP right on
small instances.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence


@dataclass(frozen=True)
class Item:
    """One study topic: how long it takes and what it is worth."""

    name: str
    hours: int
    marks: int

    @property
    def ratio(self) -> float:
        return self.marks / self.hours


@dataclass
class Plan:
    """The chosen topics and their totals."""

    selected: List[Item] = field(default_factory=list)
    value: int = 0
    hours: int = 0
    algorithm: str = "dp"

    @property
    def names(self) -> List[str]:
        return [item.name for item in self.selected]

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "value": self.value,
            "hours": self.hours,
            "topics": [
                {"name": item.name, "hours": item.hours, "marks": item.marks}
                for item in self.selected
            ],
        }


def _validate(items: Sequence[Item], budget: int) -> None:
    if budget < 0:
        raise ValueError("budget must not be negative")
    for item in items:
        if item.hours <= 0:
            raise ValueError(f"topic {item.name!r} must take at least one hour")
        if item.marks < 0:
            raise ValueError(f"topic {item.name!r} must not have negative marks")


# ----------------------------------------------------------------------
# exact solution
# ----------------------------------------------------------------------
def solve_dp(items: Sequence[Item], budget: int) -> Plan:
    """Exact 0/1 knapsack by dynamic programming.

    ``dp[w]`` is the best mark total reachable with exactly ``w`` hours of
    capacity, and it is updated in place from high ``w`` to low so that each
    topic is used at most once. ``keep`` is a bit matrix recording which
    updates actually improved ``dp``; walking it backwards rebuilds the set of
    chosen topics without storing the whole table.
    """
    _validate(items, budget)
    items = list(items)
    count = len(items)
    dp = [0] * (budget + 1)
    keep = bytearray(count * (budget + 1))

    for index, item in enumerate(items):
        hours, marks = item.hours, item.marks
        if hours > budget:
            continue  # cannot fit at all, keep[] stays zero for this row
        row = index * (budget + 1)
        for capacity in range(budget, hours - 1, -1):
            candidate = dp[capacity - hours] + marks
            if candidate > dp[capacity]:
                dp[capacity] = candidate
                keep[row + capacity] = 1

    chosen: List[Item] = []
    capacity = budget
    for index in range(count - 1, -1, -1):
        if keep[index * (budget + 1) + capacity]:
            item = items[index]
            chosen.append(item)
            capacity -= item.hours
    chosen.reverse()

    return Plan(
        selected=chosen,
        value=sum(item.marks for item in chosen),
        hours=sum(item.hours for item in chosen),
        algorithm="dp",
    )


def brute_force(items: Sequence[Item], budget: int) -> Plan:
    """Try every subset. Exponential, and only used to check small instances."""
    _validate(items, budget)
    items = list(items)
    best = Plan(algorithm="brute-force")
    for size in range(len(items) + 1):
        for subset in itertools.combinations(items, size):
            hours = sum(item.hours for item in subset)
            if hours > budget:
                continue
            marks = sum(item.marks for item in subset)
            if marks > best.value:
                best = Plan(selected=list(subset), value=marks, hours=hours,
                            algorithm="brute-force")
    return best


# ----------------------------------------------------------------------
# baselines
# ----------------------------------------------------------------------
def greedy_by_ratio(items: Sequence[Item], budget: int) -> Plan:
    """Sort by marks per hour and take every topic that still fits.

    This is optimal for the *fractional* knapsack, which is why it is the
    natural baseline, and it is where the 0/1 version can beat it.
    """
    _validate(items, budget)
    ordered = sorted(items, key=lambda item: (-item.ratio, -item.marks, item.name))
    selected: List[Item] = []
    remaining = budget
    for item in ordered:
        if item.hours <= remaining:
            selected.append(item)
            remaining -= item.hours
    return Plan(
        selected=selected,
        value=sum(item.marks for item in selected),
        hours=sum(item.hours for item in selected),
        algorithm="greedy-ratio",
    )


def greedy_by_value(items: Sequence[Item], budget: int) -> Plan:
    """Sort by marks alone and take what fits - the weakest sensible baseline."""
    _validate(items, budget)
    ordered = sorted(items, key=lambda item: (-item.marks, item.hours, item.name))
    selected: List[Item] = []
    remaining = budget
    for item in ordered:
        if item.hours <= remaining:
            selected.append(item)
            remaining -= item.hours
    return Plan(
        selected=selected,
        value=sum(item.marks for item in selected),
        hours=sum(item.hours for item in selected),
        algorithm="greedy-value",
    )


# ----------------------------------------------------------------------
# comparison
# ----------------------------------------------------------------------
def compare(items: Sequence[Item], budget: int) -> Dict[str, object]:
    """Run the exact solver and both greedy baselines on one instance."""
    optimal = solve_dp(items, budget)
    ratio = greedy_by_ratio(items, budget)
    by_value = greedy_by_value(items, budget)
    return {
        "budget": budget,
        "topics": len(items),
        "optimal_value": optimal.value,
        "optimal_hours": optimal.hours,
        "optimal_topics": optimal.names,
        "greedy_ratio_value": ratio.value,
        "greedy_ratio_topics": ratio.names,
        "greedy_value_value": by_value.value,
        "greedy_value_topics": by_value.names,
        "gap_ratio": optimal.value - ratio.value,
        "gap_value": optimal.value - by_value.value,
        "greedy_is_optimal": optimal.value == ratio.value,
    }


def format_plan(plan: Plan, budget: int) -> str:
    """Render one plan as a small text table."""
    lines = [
        f"{plan.algorithm}: {plan.value} marks in {plan.hours} of {budget} hours",
        f"{'topic':<28}{'hours':>6}{'marks':>7}{'marks/hour':>12}",
    ]
    for item in sorted(plan.selected, key=lambda i: (-i.ratio, i.name)):
        lines.append(
            f"{item.name:<28}{item.hours:>6}{item.marks:>7}{item.ratio:>12.2f}"
        )
    return "\n".join(lines)


def load_topics(path: str) -> List[Item]:
    """Load a JSON list of topics: ``[{"name": ..., "hours": ..., "marks": ...}]``."""
    import json

    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    records = payload["topics"] if isinstance(payload, dict) else payload
    return [Item(name=r["name"], hours=int(r["hours"]), marks=int(r["marks"])) for r in records]
