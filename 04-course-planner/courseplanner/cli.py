"""Command line entry point for the course planner.

Examples
--------
    python3 -m courseplanner.cli --data data/courses.json
    python3 -m courseplanner.cli --data data/courses.json --max-credits 12
    python3 -m courseplanner.cli --data data/cyclic.json --check
"""

from __future__ import annotations

import argparse
import json
import sys

from .graph import CourseGraph, CycleError
from .planner import build_plan, check_plan, format_plan, load_catalogue


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="course-planner",
        description="Plan university semesters from a prerequisite graph.",
    )
    parser.add_argument("--data", required=True, help="path to the course catalogue JSON")
    parser.add_argument(
        "--max-credits",
        type=int,
        default=18,
        help="credit cap per semester (default: 18)",
    )
    parser.add_argument(
        "--algorithm",
        choices=["kahn", "dfs"],
        default="kahn",
        help="topological sort used to order the courses (default: kahn)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="only validate the graph and the resulting plan",
    )
    parser.add_argument("--json", action="store_true", help="print the plan as JSON")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        graph = load_catalogue(args.data)
    except (OSError, ValueError, KeyError) as error:
        print(f"error: cannot load catalogue: {error}", file=sys.stderr)
        return 2

    print(
        f"Loaded {graph.order} courses and {graph.size} prerequisite edges.",
        file=sys.stderr,
    )

    if args.check:
        try:
            graph.topological_sort_kahn()
        except CycleError as error:
            print(f"INVALID: {error}")
            for cycle in graph.find_all_cycles():
                print("  cycle: " + " -> ".join(cycle))
            return 1
        warnings = graph.validate()
        for warning in warnings:
            print(f"warning: {warning}")
        print("Graph is a valid DAG.")
        plan = build_plan(graph, max_credits=args.max_credits, algorithm=args.algorithm)
        problems = check_plan(graph, plan)
        for problem in problems:
            print(f"problem: {problem}")
        print("Plan check: OK" if not problems else "Plan check: FAILED")
        return 0 if not problems else 1

    try:
        plan = build_plan(graph, max_credits=args.max_credits, algorithm=args.algorithm)
    except CycleError as error:
        print(f"error: {error}", file=sys.stderr)
        for cycle in graph.find_all_cycles():
            print("  cycle: " + " -> ".join(cycle), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(plan.to_dict(), indent=2))
    else:
        print(format_plan(graph, plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
