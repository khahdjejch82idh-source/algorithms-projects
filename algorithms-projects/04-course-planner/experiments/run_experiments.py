"""Reproduce the measurements quoted in report.md.

    python3 experiments/run_experiments.py

Writes results/scaling.csv, results/plan_cap18.csv, results/scaling.png and
results/semester_load.png. Everything is deterministic: the random DAGs use a
fixed seed.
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

from courseplanner.graph import CourseGraph  # noqa: E402
from courseplanner.planner import build_plan, check_plan, layers  # noqa: E402

SIZES = [100, 250, 500, 1000, 2000, 4000]
EDGES_PER_VERTEX = 2.0
REPEATS = 5


def random_dag(vertices: int, edges_per_vertex: float, seed: int) -> CourseGraph:
    """Random DAG: an edge only ever points from a lower index to a higher one."""
    codes = [f"C{index:05d}" for index in range(vertices)]
    prerequisites = {code: [] for code in codes}
    rng = random.Random(seed)
    target_edges = int(vertices * edges_per_vertex)
    while sum(len(v) for v in prerequisites.values()) < target_edges:
        source = rng.randrange(vertices - 1)
        target = rng.randrange(source + 1, min(vertices, source + 40))
        if codes[source] not in prerequisites[codes[target]]:
            prerequisites[codes[target]].append(codes[source])
    return CourseGraph(
        [
            {
                "code": code,
                "name": code,
                "credits": rng.choice([3, 3, 3, 4]),
                "prerequisites": prerequisites[code],
            }
            for code in codes
        ]
    )


def timed(function, *args):
    """Median of REPEATS runs, in milliseconds."""
    samples = []
    result = None
    for _ in range(REPEATS):
        start = time.perf_counter()
        result = function(*args)
        samples.append((time.perf_counter() - start) * 1000.0)
    return statistics.median(samples), result


def measure_scaling() -> list:
    rows = []
    for vertices in SIZES:
        graph = random_dag(vertices, EDGES_PER_VERTEX, seed=vertices)
        kahn_ms, kahn_order = timed(graph.topological_sort_kahn)
        dfs_ms, dfs_order = timed(graph.topological_sort_dfs)
        layer_ms, layer_map = timed(layers, graph, kahn_order)
        plan_ms, plan = timed(build_plan, graph, 18)

        position = {code: index for index, code in enumerate(kahn_order)}
        assert len(kahn_order) == graph.order and set(kahn_order) == set(graph.courses)
        for code, record in graph.courses.items():
            for prereq in record["prerequisites"]:
                assert position[prereq] < position[code]
        assert sorted(dfs_order) == sorted(kahn_order)
        assert check_plan(graph, plan) == []
        assert max(layer_map.values()) >= 1

        rows.append(
            {
                "vertices": graph.order,
                "edges": graph.size,
                "kahn_ms": round(kahn_ms, 3),
                "dfs_ms": round(dfs_ms, 3),
                "layers_ms": round(layer_ms, 3),
                "build_plan_ms": round(plan_ms, 3),
                "semesters": len(plan.semesters),
                "max_layer": max(layer_map.values()),
            }
        )
        print(rows[-1])
    return rows


def write_csv(path: str, rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def plot_scaling(rows: list) -> None:
    vertices = [row["vertices"] for row in rows]
    plt.figure(figsize=(7, 4.2))
    plt.plot(vertices, [row["kahn_ms"] for row in rows], "o-", label="Kahn (heap)")
    plt.plot(vertices, [row["dfs_ms"] for row in rows], "s-", label="DFS post-order")
    plt.plot(vertices, [row["build_plan_ms"] for row in rows], "^-", label="build_plan")
    plt.xscale("log")
    plt.yscale("log")
    plt.xlabel("vertices V (log scale)")
    plt.ylabel("median time, ms (log scale)")
    plt.title("Topological sort on random DAGs (E ~ 2V)")
    plt.grid(True, which="both", alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS, "scaling.png"), dpi=150)
    plt.close()


def plot_semester_load(graph: CourseGraph) -> None:
    plan = build_plan(graph, max_credits=18)
    numbers = [semester.number for semester in plan.semesters]
    credits = [semester.credits for semester in plan.semesters]
    plt.figure(figsize=(7, 4.2))
    bars = plt.bar([str(n) for n in numbers], credits, color="#3b6ea5")
    plt.axhline(18, color="#b23b3b", linestyle="--", label="credit cap (18)")
    plt.bar_label(bars, padding=2)
    plt.xlabel("semester")
    plt.ylabel("credits")
    plt.title("Sample CS catalogue: load per semester")
    plt.ylim(0, 21)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS, "semester_load.png"), dpi=150)
    plt.close()


def main() -> int:
    os.makedirs(RESULTS, exist_ok=True)
    rows = measure_scaling()
    write_csv(os.path.join(RESULTS, "scaling.csv"), rows)

    from courseplanner.planner import load_catalogue

    catalogue = load_catalogue(os.path.join(ROOT, "data", "courses.json"))
    plan = build_plan(catalogue, max_credits=18)
    plan_rows = [
        {
            "semester": semester.number,
            "credits": semester.credits,
            "courses": " ".join(semester.courses),
        }
        for semester in plan.semesters
    ]
    write_csv(os.path.join(RESULTS, "plan_cap18.csv"), plan_rows)
    plot_scaling(rows)
    plot_semester_load(catalogue)
    print("wrote results/scaling.csv, results/plan_cap18.csv, results/scaling.png, "
          "results/semester_load.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
