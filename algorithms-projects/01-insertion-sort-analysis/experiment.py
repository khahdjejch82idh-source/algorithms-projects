"""Experiments for the insertion-sort analysis project.

For every n in ``N_VALUES`` and every input shape in ``SHAPES`` we

1. build a fresh input,
2. time ``insertion_sort`` and ``merge_sort`` on it (``REPEATS`` runs each,
   median reported),
3. record the comparison and shift counters of one extra instrumented run,

and then write

    results/results.csv                 one row per run (raw measurements)
    results/summary.csv                 one row per (algorithm, shape, n)
    results/time_vs_n_insertion.png     running time vs n, with O(n) / O(n^2) guides
    results/comparisons_vs_n.png        comparisons vs n, with n and n^2/4 guides
    results/merge_vs_insertion.png      merge sort vs insertion sort on the same inputs

Run it with::

    python experiment.py
"""

from __future__ import annotations

import csv
import random
import statistics
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: write PNG files, never open a window
import matplotlib.pyplot as plt
import numpy as np

from insertion_sort import insertion_sort
from merge_sort import merge_sort

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"

N_VALUES = [100, 200, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 4000, 5000]
SHAPES = ("sorted", "reversed", "random")
REPEATS = 3
BASE_SEED = 314
ALGORITHMS = {"insertion_sort": insertion_sort, "merge_sort": merge_sort}


def make_input(shape: str, n: int, seed: int) -> list:
    """Build a list of n distinct integers with the requested shape."""
    if shape == "sorted":
        return list(range(1, n + 1))
    if shape == "reversed":
        return list(range(n, 0, -1))
    if shape == "random":
        data = list(range(1, n + 1))
        random.Random(seed).shuffle(data)
        return data
    raise ValueError(f"unknown shape: {shape}")


def time_once(func, data: list) -> float:
    """Seconds spent sorting a copy of ``data`` (copy is made outside the timer)."""
    work = list(data)
    start = time.perf_counter()
    func(work)
    return time.perf_counter() - start


def run() -> tuple:
    """Run every measurement; return (raw_rows, summary)."""
    raw_rows = []
    summary = {}
    stats_by_cell = {}

    for shape in SHAPES:
        for n in N_VALUES:
            seed = BASE_SEED + n
            data = make_input(shape, n, seed)
            expected = sorted(data)

            for name, func in ALGORITHMS.items():
                # Correctness gate: never record a timing for a broken run.
                out, st = func(data)
                assert out == expected, f"{name} produced wrong output for {shape}, n={n}"

                times = []
                for rep in range(REPEATS):
                    t = time_once(func, data)
                    times.append(t)
                    raw_rows.append(
                        {
                            "algorithm": name,
                            "shape": shape,
                            "n": n,
                            "repetition": rep + 1,
                            "time_s": f"{t:.9f}",
                            "comparisons": st.comparisons,
                            "shifts": st.shifts,
                        }
                    )

                summary[(name, shape, n)] = {
                    "time_s": statistics.median(times),
                    "time_min_s": min(times),
                    "time_max_s": max(times),
                    "comparisons": st.comparisons,
                    "shifts": st.shifts,
                }
                stats_by_cell[(name, shape, n)] = st

            ins = summary[("insertion_sort", shape, n)]
            mer = summary[("merge_sort", shape, n)]
            print(
                f"{shape:>8} n={n:>5}  insertion {ins['time_s'] * 1e3:9.3f} ms "
                f"({ins['comparisons']:>9} cmp)   merge {mer['time_s'] * 1e3:9.3f} ms "
                f"({mer['comparisons']:>9} cmp)"
            )

    return raw_rows, summary


def write_csv(raw_rows: list, summary: dict) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    with open(RESULTS_DIR / "results.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "algorithm",
                "shape",
                "n",
                "repetition",
                "time_s",
                "comparisons",
                "shifts",
            ],
        )
        writer.writeheader()
        writer.writerows(raw_rows)

    with open(RESULTS_DIR / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "algorithm",
                "shape",
                "n",
                "median_time_s",
                "min_time_s",
                "max_time_s",
                "comparisons",
                "shifts",
                "comparisons_per_n",
                "comparisons_per_n_log2n",
            ]
        )
        for shape in SHAPES:
            for n in N_VALUES:
                for name in ALGORITHMS:
                    row = summary[(name, shape, n)]
                    writer.writerow(
                        [
                            name,
                            shape,
                            n,
                            f"{row['time_s']:.9f}",
                            f"{row['time_min_s']:.9f}",
                            f"{row['time_max_s']:.9f}",
                            row["comparisons"],
                            row["shifts"],
                            f"{row['comparisons'] / n:.3f}",
                            f"{row['comparisons'] / (n * np.log2(n)):.3f}",
                        ]
                    )


def series(summary: dict, name: str, shape: str) -> tuple:
    """(n_list, median_time_list, comparisons_list) for one algorithm/shape."""
    ns = [n for n in N_VALUES if (name, shape, n) in summary]
    times = [summary[(name, shape, n)]["time_s"] for n in ns]
    comps = [summary[(name, shape, n)]["comparisons"] for n in ns]
    return ns, times, comps


def plot_time_vs_n(summary: dict) -> None:
    """Insertion sort running time against n, with O(n) and O(n^2) guides."""
    fig, ax = plt.subplots(figsize=(8.5, 5.6))

    colours = {"sorted": "#1b7f3b", "reversed": "#b3352b", "random": "#1f5fa8"}
    for shape in SHAPES:
        ns, times, _ = series(summary, "insertion_sort", shape)
        ax.plot(ns, times, "o-", color=colours[shape], markersize=4.5, label=f"insertion sort, {shape}")

    # Reference curves.  Each is anchored on the measured point at n = 100 so
    # the slope, not the constant factor, is what the reader compares.
    n_ref = np.array([N_VALUES[0], N_VALUES[-1]], dtype=float)
    t_lin = summary[("insertion_sort", "sorted", N_VALUES[0])]["time_s"] * (n_ref / N_VALUES[0])
    t_quad = summary[("insertion_sort", "random", N_VALUES[0])]["time_s"] * (n_ref / N_VALUES[0]) ** 2
    ax.plot(n_ref, t_lin, "k--", linewidth=1.2, label="O(n) guide (through sorted, n=100)")
    ax.plot(n_ref, t_quad, "k:", linewidth=1.4, label="O(n^2) guide (through random, n=100)")

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("input size n")
    ax.set_ylabel("running time (seconds)")
    ax.set_title("Insertion sort: running time vs n (log-log)")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "time_vs_n_insertion.png", dpi=150)
    plt.close(fig)


def plot_comparisons_vs_n(summary: dict) -> None:
    """Comparison counts against n, with n and n^2/4 guides."""
    fig, ax = plt.subplots(figsize=(8.5, 5.6))

    colours = {"sorted": "#1b7f3b", "reversed": "#b3352b", "random": "#1f5fa8"}
    for shape in SHAPES:
        ns, _, comps = series(summary, "insertion_sort", shape)
        ax.plot(ns, comps, "o-", color=colours[shape], markersize=4.5, label=f"insertion sort, {shape}")

    n_ref = np.array([N_VALUES[0], N_VALUES[-1]], dtype=float)
    ax.plot(n_ref, n_ref, "k--", linewidth=1.2, label="n comparisons")
    ax.plot(n_ref, n_ref**2 / 4, "k:", linewidth=1.4, label="n^2/4 comparisons")

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("input size n")
    ax.set_ylabel("key comparisons")
    ax.set_title("Insertion sort: comparisons vs n (log-log)")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "comparisons_vs_n.png", dpi=150)
    plt.close(fig)


def plot_merge_vs_insertion(summary: dict) -> None:
    """One panel per input shape: merge sort against insertion sort."""
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.6), sharey=True)

    for ax, shape in zip(axes, SHAPES):
        ns_i, times_i, _ = series(summary, "insertion_sort", shape)
        ns_m, times_m, _ = series(summary, "merge_sort", shape)
        ax.plot(ns_i, times_i, "o-", color="#b3352b", markersize=4, label="insertion sort")
        ax.plot(ns_m, times_m, "s-", color="#1f5fa8", markersize=4, label="merge sort")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{shape} input")
        ax.set_xlabel("input size n")
        ax.grid(True, which="both", alpha=0.3)

    axes[0].set_ylabel("running time (seconds)")
    axes[0].legend(fontsize=8.5)
    fig.suptitle("Merge sort vs insertion sort on the same inputs (log-log)")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "merge_vs_insertion.png", dpi=150)
    plt.close(fig)


def print_headline(summary: dict) -> None:
    """Print the few numbers the report quotes."""
    smallest, largest = N_VALUES[0], N_VALUES[-1]
    growth = largest / smallest
    print("\nHeadline numbers")
    print(f"  n range: {smallest} -> {largest}  (x{growth:.0f})")
    for shape in SHAPES:
        t0 = summary[("insertion_sort", shape, smallest)]["time_s"]
        t1 = summary[("insertion_sort", shape, largest)]["time_s"]
        m1 = summary[("merge_sort", shape, largest)]["time_s"]
        verdict = (
            f"insertion is {m1 / t1:.1f}x faster than merge sort"
            if t1 < m1
            else f"merge sort is {t1 / m1:.1f}x faster"
        )
        print(
            f"  {shape:>8}: insertion x{t1 / t0:8.1f} slower at n={largest} "
            f"({t0 * 1e3:.3f} ms -> {t1 * 1e3:.2f} ms); merge sort {m1 * 1e3:.2f} ms ({verdict})"
        )
    for n in (1000, 5000):
        c_sorted = summary[("insertion_sort", "sorted", n)]["comparisons"]
        c_rev = summary[("insertion_sort", "reversed", n)]["comparisons"]
        print(f"  n={n}: insertion comparisons sorted={c_sorted}, reversed={c_rev}, n(n-1)/2={n * (n - 1) // 2}")


def main() -> None:
    raw_rows, summary = run()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(raw_rows, summary)
    plot_time_vs_n(summary)
    plot_comparisons_vs_n(summary)
    plot_merge_vs_insertion(summary)
    print_headline(summary)
    print(f"\nWrote {len(raw_rows)} rows to {RESULTS_DIR / 'results.csv'} and 3 plots.")


if __name__ == "__main__":
    main()
