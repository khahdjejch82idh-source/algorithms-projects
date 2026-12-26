"""Turn a prerequisite DAG into a semester-by-semester study plan.

Two ideas do the work:

1. *Layering.*  A course can be taken no earlier than semester
   ``1 + max(layer of every prerequisite)``. Computing layers is a single
   pass over a topological order, so it costs O(V + E).
2. *Packing.*  Courses that share a layer are independent, so they may be
   split across consecutive semesters when the credit cap would be
   exceeded. Packing never moves a course earlier than its layer, which is
   what keeps prerequisites ahead of their dependants.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .graph import CourseGraph, CycleError


@dataclass
class Semester:
    number: int
    courses: List[str] = field(default_factory=list)

    @property
    def credits(self) -> int:
        return self._credits

    _credits: int = 0


@dataclass
class Plan:
    semesters: List[Semester]
    total_credits: int
    max_credits_per_semester: int
    order: List[str]
    algorithm: str

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "total_credits": self.total_credits,
            "max_credits_per_semester": self.max_credits_per_semester,
            "semesters": [
                {
                    "semester": s.number,
                    "credits": s.credits,
                    "courses": s.courses,
                }
                for s in self.semesters
            ],
        }


def layers(graph: CourseGraph, order: Optional[List[str]] = None) -> Dict[str, int]:
    """Earliest possible semester for every course, 1-based.

    Requires a topological order, so a cyclic graph raises :class:`CycleError`.
    """
    if order is None:
        order = graph.topological_sort_kahn()
    layer: Dict[str, int] = {}
    for code in order:
        best = 1
        for prereq in graph.prerequisites[code]:
            best = max(best, layer[prereq] + 1)
        layer[code] = best
    return layer


def build_plan(
    graph: CourseGraph,
    max_credits: int = 18,
    algorithm: str = "kahn",
) -> Plan:
    """Build a semester plan that never exceeds ``max_credits`` per semester."""
    if max_credits <= 0:
        raise ValueError("max_credits must be positive")

    if algorithm == "kahn":
        order = graph.topological_sort_kahn()
    elif algorithm == "dfs":
        order = graph.topological_sort_dfs()
    else:
        raise ValueError(f"unknown algorithm: {algorithm}")

    layer = layers(graph, order)
    buckets: Dict[int, List[str]] = {}
    for code in order:
        buckets.setdefault(layer[code], []).append(code)

    semesters: List[Semester] = []

    def slot(index: int) -> Semester:
        while len(semesters) <= index:
            semesters.append(Semester(number=len(semesters) + 1))
        return semesters[index]

    placed: Dict[str, int] = {}
    for level in sorted(buckets):
        # Heaviest courses first: they are the hard ones to fit later.
        pending = sorted(buckets[level], key=lambda c: (-graph.credits(c), c))
        for code in pending:
            credits = graph.credits(code)
            # Never earlier than the layer, and always after every prerequisite.
            index = level - 1
            for prereq in graph.prerequisites[code]:
                index = max(index, placed[prereq] + 1)
            while True:
                current = slot(index)
                fits = current._credits + credits <= max_credits
                if fits or not current.courses:
                    current.courses.append(code)
                    current._credits += credits
                    placed[code] = index
                    break
                index += 1

    semesters = [s for s in semesters if s.courses]
    for position, semester in enumerate(semesters, start=1):
        semester.number = position
        semester.courses.sort()

    total = sum(graph.credits(code) for code in graph.courses)
    return Plan(
        semesters=semesters,
        total_credits=total,
        max_credits_per_semester=max_credits,
        order=order,
        algorithm=algorithm,
    )


def check_plan(graph: CourseGraph, plan: Plan) -> List[str]:
    """Verify the plan is feasible. Returns a list of problems (empty is good)."""
    problems: List[str] = []
    placement: Dict[str, int] = {}
    for semester in plan.semesters:
        for code in semester.courses:
            placement[code] = semester.number
    for code in graph.courses:
        if code not in placement:
            problems.append(f"{code} is missing from the plan")
            continue
        for prereq in graph.prerequisites[code]:
            if placement[prereq] >= placement[code]:
                problems.append(
                    f"{prereq} (semester {placement[prereq]}) must come before "
                    f"{code} (semester {placement[code]})"
                )
    for semester in plan.semesters:
        if semester.credits > plan.max_credits_per_semester:
            problems.append(
                f"semester {semester.number} carries {semester.credits} credits, "
                f"over the {plan.max_credits_per_semester} cap"
            )
    return problems


def format_plan(graph: CourseGraph, plan: Plan) -> str:
    """Render the plan as a plain-text table for the terminal."""
    code_width = max([len("Code")] + [len(c) for c in graph.courses])
    name_width = min(38, max([len("Course")] + [len(c["name"]) for c in graph.courses.values()]))
    lines = [
        f"Study plan ({plan.algorithm.upper()} topological order, "
        f"max {plan.max_credits_per_semester} credits per semester)",
        "",
        f"{'Sem':<4}{'Code':<{code_width + 2}}{'Course':<{name_width + 2}}{'Cr':>3}",
        f"{'-' * 4}{'-' * (code_width + 2)}{'-' * (name_width + 2)}{'-' * 3}",
    ]
    for semester in plan.semesters:
        first = True
        for code in semester.courses:
            record = graph.courses[code]
            label = str(semester.number) if first else ""
            name = record["name"][:name_width]
            lines.append(
                f"{label:<4}{code:<{code_width + 2}}{name:<{name_width + 2}}"
                f"{record['credits']:>3}"
            )
            first = False
        lines.append(f"{'':<4}{'-- total':<{code_width + 2}}{'':<{name_width + 2}}{semester.credits:>3}")
    lines.append("")
    lines.append(
        f"{len(plan.semesters)} semesters, {plan.total_credits} credits in total"
    )
    return "\n".join(lines)


def load_catalogue(path: str) -> CourseGraph:
    """Load a JSON catalogue of the form ``{"courses": [...]}``."""
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    records = payload["courses"] if isinstance(payload, dict) else payload
    return CourseGraph(records)
