"""Benchmark lab: insertion sort vs merge sort vs quicksort vs Python's sorted().

For every input size in ``N_VALUES`` and every input shape in ``SHAPES`` the
script times each algorithm ``REPEATS`` times with ``time.perf_counter`` and
writes

    results/results.csv                     one row per timed run
    results/summary.csv                     one row per (algorithm, shape, n)
    results/time_vs_n_by_shape.png          one panel per input shape
    results/time_vs_n_by_algorithm.png      one panel per algorithm
    results/slowdown_vs_builtin.png         how many times slower than sorted()

A single run that exceeds ``RUN_TIMEOUT_S`` is aborted with a SIGALRM alarm and
recorded as a timeout.  That is not a workaround: it is the honest way to say
"insertion sort at n = 100000 would take minutes", and the report projects the
missing points from a power-law fit of the points that were measured.

Usage::

    python benchmark.py                     # the full grid from the report
    python benchmark.py --repeats 1 --timeout 1.0   # a quick run
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import math
import random
import signal
import statistics
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from sorts import SORTS

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"

N_VALUES = [1_000, 3_000, 10_000, 30_000, 100_000]
SHAPES = ("sorted", "reversed", "random")
ALGORITHMS = ("insertion", "merge", "quick", "builtin")
REPEATS = 3
RUN_TIMEOUT_S = 5.0
BASE_SEED = 2026

STYLE = {
    "insertion": dict(color="#b3352b", marker="o"),
    "merge": dict(color="#1f5fa8", marker="s"),
    "quick": dict(color="#1b7f3b", marker="^"),
    "builtin": dict(color="#6a3d9a", marker="D"),
}


class RunTimeout(Exception):
    """Raised when one timed run exceeds the per-run budget."""


@contextlib.contextmanager
def time_limit(seconds: float):
    """Abort the enclosed block after ``seconds`` wall-clock seconds (POSIX)."""
    if not hasattr(signal, "SIGALRM"):  # pragma: no cover - Windows fallback
        yield
        return

    def _raise(signum, frame):  # noqa: ARG001 - signal handler signature
        raise RunTimeout()

    previous = signal.signal(signal.SIGALRM, _raise)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def make_input(shape: str, n: int, seed: int) -> list:
    """A list of n distinct integers with the requested shape."""
    if shape == "sorted":
        return list(range(1, n + 1))
    if shape == "reversed":
        return list(range(n, 0, -1))
    if shape == "random":
        data = list(range(1, n + 1))
        random.Random(seed).shuffle(data)
        return data
    raise ValueError(f"unknown shape: {shape}")


def measure(func, data: list, repeats: int, timeout_s: float):
    """Time ``func`` on fresh copies of ``data``.

    Returns ``(times, status, first_output)`` where status is ``"ok"`` or
    ``"timeout"``.  The copy of the input is made outside the timer, so list
    copying is not charged to the algorithm.  The output of the first run is
    returned so the caller can check correctness without paying for an extra
    untimed run (which, for the quadratic algorithm at n = 100000, would cost
    minutes).
    """
    times = []
    first_output = None
    for i in range(repeats):
        work = list(data)
        try:
            with time_limit(timeout_s):
                start = time.perf_counter()
                out = func(work)
                times.append(time.perf_counter() - start)
        except RunTimeout:
            return times, "timeout", first_output
        if i == 0:
            first_output = out
    return times, "ok", first_output


def run_grid(repeats: int, timeout_s: float) -> dict:
    """Measure the whole grid; return {(algorithm, shape, n): cell}."""
    results = {}
    for shape in SHAPES:
        for n in N_VALUES:
            data = make_input(shape, n, BASE_SEED + n)
            expected = sorted(data)

            for algo in ALGORITHMS:
                func = SORTS[algo]
                times, status, out = measure(func, data, repeats, timeout_s)

                # Correctness gate on the run we just timed: never report a
                # timing for an algorithm that returned the wrong order.
                if status == "ok":
                    assert out == expected, f"{algo} sorted {shape} n={n} incorrectly"

                results[(algo, shape, n)] = {
                    "times": times,
                    "status": status,
                    "median": statistics.median(times) if times else None,
                }
                shown = f"{statistics.median(times) * 1e3:9.2f} ms" if times else f"> {timeout_s:.0f} s"
                print(f"{shape:>8} n={n:>7}  {algo:>9}: {shown}", flush=True)
    return results


def write_csv(results: dict, repeats: int) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    with open(RESULTS_DIR / "results.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["algorithm", "shape", "n", "repetition", "time_s", "status"])
        for shape in SHAPES:
            for n in N_VALUES:
                for algo in ALGORITHMS:
                    cell = results[(algo, shape, n)]
                    if cell["status"] == "timeout":
                        writer.writerow([algo, shape, n, "", "", "timeout"])
                        continue
                    for i, t in enumerate(cell["times"], start=1):
                        writer.writerow([algo, shape, n, i, f"{t:.9f}", "ok"])

    with open(RESULTS_DIR / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "algorithm",
                "shape",
                "n",
                "runs",
                "median_time_s",
                "min_time_s",
                "max_time_s",
                "status",
                "time_relative_to_builtin",
                "time_per_element_ns",
            ]
        )
        for shape in SHAPES:
            for n in N_VALUES:
                base = results[("builtin", shape, n)]["median"]
                for algo in ALGORITHMS:
                    cell = results[(algo, shape, n)]
                    if cell["status"] != "ok":
                        writer.writerow([algo, shape, n, 0, "", "", "", "timeout", "", ""])
                        continue
                    med = cell["median"]
                    ratio = f"{med / base:.1f}" if base else ""
                    writer.writerow(
                        [
                            algo,
                            shape,
                            n,
                            len(cell["times"]),
                            f"{med:.9f}",
                            f"{min(cell['times']):.9f}",
                            f"{max(cell['times']):.9f}",
                            "ok",
                            ratio,
                            f"{med / n * 1e9:.1f}",
                        ]
                    )


def fit_power_law(points: list):
    """Least-squares fit of ``t = c * n**p`` on log-log axes.

    Returns ``(predict, p)``; ``predict(n)`` extrapolates the measured trend.
    """
    if len(points) < 2:
        return None, None
    ns = np.log(np.array([p[0] for p in points], dtype=float))
    ts = np.log(np.array([p[1] for p in points], dtype=float))
    p, log_c = np.polyfit(ns, ts, 1)
    c = float(np.exp(log_c))
    return (lambda n: c * float(n) ** p), float(p)


def measured_points(results: dict, algo: str, shape: str) -> list:
    return [(n, results[(algo, shape, n)]["median"]) for n in N_VALUES if results[(algo, shape, n)]["status"] == "ok"]


def plot_by_shape(results: dict, repeats: int, timeout_s: float) -> None:
    """One panel per input shape, one line per algorithm, log-log."""
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.8), sharey=True)

    for ax, shape in zip(axes, SHAPES):
        for algo in ALGORITHMS:
            pts = measured_points(results, algo, shape)
            if not pts:
                continue
            ns = [p[0] for p in pts]
            ts = [p[1] for p in pts]
            label = "Python sorted()" if algo == "builtin" else f"{algo} sort"
            ax.plot(ns, ts, "-", linewidth=1.8, markersize=5, label=label, **STYLE[algo])

            # Where a cell timed out, project it from the measured trend so the
            # reader sees the whole n range, drawn as a clearly hollow marker.
            missing = [n for n in N_VALUES if results[(algo, shape, n)]["status"] == "timeout"]
            if missing:
                predict, p = fit_power_law(pts)
                if predict is not None:
                    proj_ns = [ns[-1]] + missing
                    proj_ts = [ts[-1]] + [predict(n) for n in missing]
                    ax.plot(
                        proj_ns,
                        proj_ts,
                        "--",
                        linewidth=1.4,
                        markerfacecolor="white",
                        markersize=7,
                        **STYLE[algo],
                    )
                    ax.annotate(
                        f"projected\n(fit n^{p:.1f})",
                        xy=(missing[-1], predict(missing[-1])),
                        xytext=(-6, -30),
                        textcoords="offset points",
                        fontsize=7,
                        ha="right",
                        color=STYLE[algo]["color"],
                    )

        ax.axhline(timeout_s, color="grey", linewidth=0.8, linestyle=":")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{shape} input")
        ax.set_xlabel("input size n")
        ax.grid(True, which="both", alpha=0.3)

    axes[0].set_ylabel("median running time (s)")
    axes[0].legend(fontsize=8.5, loc="upper left")
    fig.suptitle("Sorting time vs n, per input shape (log-log; dotted line = per-run budget)")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "time_vs_n_by_shape.png", dpi=150)
    plt.close(fig)


def plot_by_algorithm(results: dict) -> None:
    """One panel per algorithm, one line per input shape, log-log."""
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.5), sharex=True)

    for ax, algo in zip(axes.ravel(), ALGORITHMS):
        for shape, colour in (("sorted", "#1b7f3b"), ("reversed", "#b3352b"), ("random", "#1f5fa8")):
            pts = measured_points(results, algo, shape)
            if not pts:
                continue
            ax.plot([p[0] for p in pts], [p[1] for p in pts], "o-", color=colour, markersize=5, label=shape)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{algo} sort" if algo != "builtin" else "Python sorted()")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=8.5)
        if any(results[(algo, shape, n)]["status"] == "timeout" for shape in SHAPES for n in N_VALUES):
            ax.text(
                0.97, 0.04,
                "points beyond the last one exceeded the per-run budget\n(projection in time_vs_n_by_shape.png)",
                transform=ax.transAxes, fontsize=7.5, ha="right", va="bottom", color="#8a5a54",
            )

    for ax in axes[1]:
        ax.set_xlabel("input size n")
    for ax in axes[:, 0]:
        ax.set_ylabel("median running time (s)")
    fig.suptitle("Each algorithm on the three input shapes (log-log)")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "time_vs_n_by_algorithm.png", dpi=150)
    plt.close(fig)


def plot_slowdown(results: dict) -> None:
    """How many times slower than Python's sorted() each algorithm is."""
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.4), sharey=True)

    for ax, shape in zip(axes, SHAPES):
        for algo in ("insertion", "merge", "quick"):
            pts = measured_points(results, algo, shape)
            if not pts:
                continue
            ratios = [(n, results[(algo, shape, n)]["median"] / results[("builtin", shape, n)]["median"]) for n, _ in pts]
            ax.plot([r[0] for r in ratios], [r[1] for r in ratios], "-", linewidth=1.8, markersize=5, label=f"{algo} sort", **STYLE[algo])
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{shape} input")
        ax.set_xlabel("input size n")
        ax.grid(True, which="both", alpha=0.3)

    axes[0].set_ylabel("time / time of sorted()")
    axes[0].legend(fontsize=8.5)
    fig.suptitle("Slowdown relative to Python's sorted() (higher = worse)")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "slowdown_vs_builtin.png", dpi=150)
    plt.close(fig)


def print_headline(results: dict, timeout_s: float) -> None:
    print("\nHeadline numbers")
    biggest = N_VALUES[-1]
    for shape in SHAPES:
        parts = []
        for algo in ALGORITHMS:
            cell = results[(algo, shape, biggest)]
            parts.append(f"{algo}={cell['median'] * 1e3:.1f}ms" if cell["status"] == "ok" else f"{algo}=>{timeout_s:.0f}s")
        print(f"  n={biggest} {shape:>8}: " + "  ".join(parts))

    print("\nFitted growth exponent p in t = c*n^p (2.0 = quadratic, 1.0 = linear):")
    for algo in ALGORITHMS:
        row = []
        for shape in SHAPES:
            _, p = fit_power_law(measured_points(results, algo, shape))
            row.append(f"{shape}={p:.2f}" if p else f"{shape}=n/a")
        print(f"  {algo:>9}: " + "  ".join(row))

    print("\nRatio to Python's sorted() at each n (merge / quick / insertion):")
    for shape in SHAPES:
        for n in N_VALUES:
            base = results[("builtin", shape, n)]["median"]
            cells = []
            for algo in ("merge", "quick", "insertion"):
                cell = results[(algo, shape, n)]
                cells.append(f"{cell['median'] / base:8.1f}x" if cell["status"] == "ok" else "     n/a")
            print(f"  {shape:>8} n={n:>7}: " + "  ".join(cells))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=REPEATS, help="timed runs per cell (default 3)")
    parser.add_argument("--timeout", type=float, default=RUN_TIMEOUT_S, help="per-run budget in seconds (default 5)")
    args = parser.parse_args()

    print(f"Grid: n={N_VALUES}, shapes={SHAPES}, repeats={args.repeats}, budget={args.timeout}s\n")
    results = run_grid(args.repeats, args.timeout)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(results, args.repeats)
    plot_by_shape(results, args.repeats, args.timeout)
    plot_by_algorithm(results)
    plot_slowdown(results)
    print_headline(results, args.timeout)
    print(f"\nWrote results.csv, summary.csv and 3 plots to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
