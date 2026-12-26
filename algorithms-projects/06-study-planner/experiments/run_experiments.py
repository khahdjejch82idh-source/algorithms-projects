"""Reproduce the comparison in report.md.

    python3 experiments/run_experiments.py

Writes experiments/results/instances.csv, dp_vs_greedy.png and scaling.png.
Every generated instance uses a fixed seed, so the numbers are reproducible.
"""

from __future__ import annotations

import csv
import os
import random
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS = os.path.join(HERE, "results")
sys.path.insert(0, ROOT)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from studyplanner.knapsack import (  # noqa: E402
    Item,
    brute_force,
    greedy_by_ratio,
    greedy_by_value,
    load_topics,
    solve_dp,
)

REPEATS = 5


def hand_built_instances() -> list:
    """Named instances that show where greedy loses, plus easy cases."""
    return [
        (
            "classic_tie_break",
            [Item("A", 6, 6), Item("B", 5, 5), Item("C", 5, 5)],
            10,
        ),
        (
            "value_trap",
            [
                Item("big", 10, 20),
                Item("small1", 3, 9),
                Item("small2", 3, 9),
                Item("small3", 3, 9),
            ],
            10,
        ),
        (
            "rounding_trap",
            [Item("almost", 7, 13), Item("pair1", 4, 8), Item("pair2", 4, 8)],
            8,
        ),
        (
            "everything_fits",
            [Item("a", 2, 5), Item("b", 3, 6), Item("c", 1, 2)],
            20,
        ),
    ]


def random_instance(seed: int, topics: int, budget: int) -> list:
    rng = random.Random(seed)
    return [
        Item(f"t{index}", rng.randint(1, 8), rng.randint(2, 20))
        for index in range(topics)
    ]


def timed(function, *args, repeats: int = REPEATS):
    samples = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = function(*args)
        samples.append((time.perf_counter() - start) * 1000.0)
    return statistics.median(samples), result


def measure_instances() -> list:
    rows = []
    cases = hand_built_instances()
    for seed in range(1, 9):
        cases.append((f"random_seed{seed}", random_instance(seed, 12, 24), 24))

    for name, items, budget in cases:
        optimal = solve_dp(items, budget)
        greedy = greedy_by_ratio(items, budget)
        by_value = greedy_by_value(items, budget)
        reference = brute_force(items, budget) if len(items) <= 16 else None
        assert reference is None or reference.value == optimal.value, name
        dp_ms, _ = timed(solve_dp, items, budget)
        rows.append(
            {
                "instance": name,
                "topics": len(items),
                "budget": budget,
                "dp_value": optimal.value,
                "greedy_ratio_value": greedy.value,
                "greedy_value_value": by_value.value,
                "gap_vs_ratio": optimal.value - greedy.value,
                "gap_vs_value": optimal.value - by_value.value,
                "greedy_ratio_is_optimal": optimal.value == greedy.value,
                "dp_hours_used": optimal.hours,
                "dp_ms": round(dp_ms, 4),
            }
        )
        print(rows[-1])
    return rows


def measure_scaling() -> list:
    """Time both solvers and average the greedy loss over five seeds per size."""
    rows = []
    # A budget of about two hours per topic is roughly half of the available
    # study time, so both solvers have to make real choices.
    for topics in (10, 20, 40, 80, 160, 320):
        budget = topics * 2
        dp_ms_samples, greedy_ms_samples = [], []
        loss_ratio, loss_value = [], []
        for seed in range(1, 6):
            items = random_instance(seed=seed * 1000 + topics, topics=topics,
                                    budget=budget)
            dp_ms, plan = timed(solve_dp, items, budget, repeats=3)
            greedy_ms, ratio_plan = timed(greedy_by_ratio, items, budget, repeats=3)
            value_plan = greedy_by_value(items, budget)
            assert plan.value >= ratio_plan.value and plan.value >= value_plan.value
            dp_ms_samples.append(dp_ms)
            greedy_ms_samples.append(greedy_ms)
            if plan.value:
                loss_ratio.append(100.0 * (plan.value - ratio_plan.value) / plan.value)
                loss_value.append(100.0 * (plan.value - value_plan.value) / plan.value)
        rows.append(
            {
                "topics": topics,
                "budget": budget,
                "table_cells": topics * budget,
                "dp_ms": round(statistics.median(dp_ms_samples), 3),
                "greedy_ms": round(statistics.median(greedy_ms_samples), 3),
                "mean_greedy_ratio_loss_pct": round(statistics.mean(loss_ratio), 3),
                "mean_greedy_value_loss_pct": round(statistics.mean(loss_value), 3),
                "seeds": 5,
            }
        )
        print(rows[-1])
    return rows


def write_csv(path: str, rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def plot_instances(rows: list, path: str) -> None:
    names = [row["instance"].replace("_", "\n") for row in rows]
    positions = range(len(rows))
    width = 0.27

    figure, (left, right) = plt.subplots(1, 2, figsize=(12.5, 4.6))
    left.bar([p - width for p in positions], [r["dp_value"] for r in rows],
             width, label="DP (optimal)", color="#3b6ea5")
    left.bar(list(positions), [r["greedy_ratio_value"] for r in rows],
             width, label="greedy by marks/hour", color="#d08b3b")
    left.bar([p + width for p in positions], [r["greedy_value_value"] for r in rows],
             width, label="greedy by marks", color="#8a8a8a")
    left.set_xticks(list(positions))
    left.set_xticklabels(names, rotation=90, fontsize=7)
    left.set_ylabel("expected marks")
    left.set_title("Exact DP against the two greedy baselines")
    left.legend(fontsize=8)
    left.grid(axis="y", alpha=0.3)

    losses = [100.0 * r["gap_vs_ratio"] / r["dp_value"] if r["dp_value"] else 0.0
              for r in rows]
    right.set_xticks(list(positions))
    right.bar(list(positions), losses, color="#b23b3b")
    right.set_xticklabels(names, rotation=90, fontsize=7)
    right.set_ylabel("marks lost by greedy, % of optimum")
    right.set_title("Where greedy loses")
    right.grid(axis="y", alpha=0.3)

    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_scaling(rows: list, path: str) -> None:
    cells = [row["table_cells"] for row in rows]
    figure, (left, right) = plt.subplots(1, 2, figsize=(11, 4.3))
    left.plot(cells, [row["dp_ms"] for row in rows], "o-", label="DP, O(n*W)")
    left.plot(cells, [row["greedy_ms"] for row in rows], "s-", label="greedy, O(n log n)")
    left.set_xscale("log")
    left.set_yscale("log")
    left.set_xlabel("table cells n*W (log scale)")
    left.set_ylabel("median time, ms (log scale)")
    left.set_title("Running time against the DP table size")
    left.grid(True, which="both", alpha=0.3)
    left.legend(fontsize=8)

    topics = [row["topics"] for row in rows]
    right.plot(topics, [row["mean_greedy_ratio_loss_pct"] for row in rows], "o-",
               label="greedy by marks/hour")
    right.plot(topics, [row["mean_greedy_value_loss_pct"] for row in rows], "s--",
               label="greedy by marks")
    right.set_xscale("log")
    right.set_xlabel("topics (log scale)")
    right.set_ylabel("mean marks lost, % of optimum")
    right.set_title("Quality gap, mean of five seeds per size")
    right.grid(alpha=0.3)
    right.legend(fontsize=8)

    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def main() -> int:
    os.makedirs(RESULTS, exist_ok=True)
    rows = measure_instances()
    write_csv(os.path.join(RESULTS, "instances.csv"), rows)
    plot_instances(rows, os.path.join(RESULTS, "dp_vs_greedy.png"))

    scaling = measure_scaling()
    write_csv(os.path.join(RESULTS, "scaling.csv"), scaling)
    plot_scaling(scaling, os.path.join(RESULTS, "scaling.png"))

    topics = load_topics(os.path.join(ROOT, "data", "topics.json"))
    plan = solve_dp(topics, 20)
    greedy = greedy_by_ratio(topics, 20)
    write_csv(
        os.path.join(RESULTS, "catalogue_budget20.csv"),
        [
            {
                "topic": item.name,
                "hours": item.hours,
                "marks": item.marks,
                "marks_per_hour": round(item.ratio, 3),
                "in_dp_plan": item.name in plan.names,
                "in_greedy_plan": item.name in greedy.names,
            }
            for item in topics
        ],
    )
    print(f"catalogue: dp {plan.value} marks in {plan.hours} h, "
          f"greedy {greedy.value} marks in {greedy.hours} h")
    print("wrote instances.csv, scaling.csv, catalogue_budget20.csv, "
          "dp_vs_greedy.png, scaling.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
