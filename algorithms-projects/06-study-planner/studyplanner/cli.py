"""Command line front end for the study planner.

    python3 -m studyplanner.cli --data data/topics.json --budget 20
    python3 -m studyplanner.cli --data data/topics.json --budget 12 --json
    python3 -m studyplanner.cli --data data/topics.json --budget 20 --verify
"""

from __future__ import annotations

import argparse
import json
import sys

from .knapsack import (
    brute_force,
    compare,
    format_plan,
    greedy_by_ratio,
    greedy_by_value,
    load_topics,
    solve_dp,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="study-planner",
        description="Choose the topics that maximise expected marks for a study budget.",
    )
    parser.add_argument("--data", required=True, help="path to the topics JSON file")
    parser.add_argument("--budget", type=int, required=True, help="total study hours")
    parser.add_argument(
        "--baseline",
        choices=["ratio", "value", "both"],
        default="both",
        help="which greedy baseline to run (default: both)",
    )
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="also run brute force and confirm the DP result (slow above ~18 topics)",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        topics = load_topics(args.data)
    except (OSError, ValueError, KeyError) as error:
        print(f"error: cannot load topics: {error}", file=sys.stderr)
        return 2

    try:
        optimal = solve_dp(topics, args.budget)
        result = compare(topics, args.budget)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.verify:
        reference = brute_force(topics, args.budget)
        if reference.value != optimal.value:
            print(
                f"MISMATCH: DP found {optimal.value}, brute force found {reference.value}",
                file=sys.stderr,
            )
            return 1
        print(f"verified against brute force: both find {optimal.value} marks")

    if args.json:
        payload = {
            "budget": args.budget,
            "topics": len(topics),
            "optimal": optimal.to_dict(),
            "greedy_ratio": greedy_by_ratio(topics, args.budget).to_dict(),
            "greedy_value": greedy_by_value(topics, args.budget).to_dict(),
            "comparison": {k: v for k, v in result.items() if k != "topics"},
        }
        print(json.dumps(payload, indent=2))
        return 0

    print(f"{len(topics)} topics, budget {args.budget} hours")
    print()
    print(format_plan(optimal, args.budget))
    if args.baseline in ("ratio", "both"):
        print()
        print(format_plan(greedy_by_ratio(topics, args.budget), args.budget))
    if args.baseline in ("value", "both"):
        print()
        print(format_plan(greedy_by_value(topics, args.budget), args.budget))
    print()
    print(
        f"optimal {result['optimal_value']} marks, "
        f"greedy-by-ratio {result['greedy_ratio_value']}, "
        f"greedy-by-value {result['greedy_value_value']} "
        f"(greedy is {'optimal' if result['greedy_is_optimal'] else 'suboptimal'} here)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
