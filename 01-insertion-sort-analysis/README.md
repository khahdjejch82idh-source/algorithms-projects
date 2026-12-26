# Insertion Sort Analysis

An experiment on insertion sort: the algorithm is instrumented so it reports how
many key comparisons and element writes it performs, then it is timed against
merge sort on three input shapes and the measurements are plotted against O(n)
and O(n^2) reference curves.

Everything runs offline. The only dependencies are `matplotlib` and `numpy`,
both used for plotting.

## Files

| File | What it is |
| --- | --- |
| `insertion_sort.py` | Insertion sort, counting comparisons and writes. Returns a sorted copy. |
| `merge_sort.py` | Top-down merge sort with the same counters, used as the O(n log n) baseline. |
| `sortstats.py` | The `SortStats` counter object shared by both sorts. |
| `experiment.py` | Runs the grid of sizes and input shapes, writes the CSV files and the three plots. |
| `test_sorts.py` | 24 unit tests: correctness, edge cases, stability, and the exact comparison counts of insertion sort. |
| `results/results.csv` | One row per timed run: algorithm, shape, n, repetition, time, comparisons, shifts. |
| `results/summary.csv` | One row per (algorithm, shape, n): median/min/max time, counts, and normalised counts. |
| `results/time_vs_n_insertion.png` | Insertion sort time against n, with O(n) and O(n^2) guides overlaid. |
| `results/comparisons_vs_n.png` | Comparison counts against n, with n and n^2/4 guides. |
| `results/merge_vs_insertion.png` | Merge sort against insertion sort on the same inputs. |
| `report.md` | Two-page write-up: problem, method, complexity, experiments, conclusion. |

## How to run

```bash
pip install -r requirements.txt

# unit tests (standard library only, no pytest needed)
python -m unittest test_sorts -v

# the experiment: about 15 seconds, rewrites results/
python experiment.py
```

The experiment takes roughly 15 seconds, almost all of it insertion sort at
n = 5000 on the reversed input.

## What the results show

Measured on CPython 3.10, median of 3 runs per cell, n from 100 to 5000:

| Shape | n = 100 | n = 5000 | Growth (n x50) | What it means |
| --- | --- | --- | --- | --- |
| sorted | 0.015 ms | 0.82 ms | x55 | linear, as predicted |
| random | 0.36 ms | 925 ms | x2542 | quadratic, as predicted |
| reversed | 0.74 ms | 1841 ms | x2480 | quadratic, and 2x the random cost |

Merge sort over the same range stays between 0.13 ms and 13.3 ms, so the two
curves cross early and the gap widens with every doubling of n.

Three things the numbers make concrete:

1. **Comparison counts match the closed form exactly.** At n = 1000 insertion
   sort makes 999 comparisons on sorted input and 499500 on reversed input, and
   499500 is exactly n(n-1)/2. The tests assert both, so a regression in the
   counting would fail the suite.
2. **The sorted input is the interesting case.** Insertion sort on sorted input
   is 13.5x faster than merge sort at n = 5000, because it does one comparison
   per element and never shifts. It is the only case where the quadratic
   algorithm wins, and it wins at every size tested.
3. **The same code is 2000x apart depending on the input.** That is the whole
   point of the worst-case analysis: the algorithm did not change, the input
   shape did.

## Reading the plots

`time_vs_n_insertion.png` is log-log so the growth rate is the slope. The sorted
line is parallel to the O(n) guide, the random line is parallel to the O(n^2)
guide, and the reversed line is parallel to O(n^2) but sits a constant factor
above it (about 2x the comparisons, since every element travels the whole way
down the sorted prefix).

`comparisons_vs_n.png` shows the same story in counts instead of seconds, which
is the cleaner measurement: it is deterministic, so it has no timing noise at
all. Note that `comparisons / (n log2 n)` in `summary.csv` grows steadily for
insertion sort (0.08 on sorted input to 203 on reversed input at n = 5000) and
stays near 0.5 for merge sort, which is the n log n signature.

## Caveats

* Timings are from one machine, one Python build, one run. The absolute numbers
  are not portable; the slopes are.
* The counter definitions matter: `shifts` counts every element write that moves
  a value, including the final placement of the key, and merge sort counts the
  writes back from its temporary buffers but not the copies into them. Both are
  documented in `sortstats.py`.
* `n = 5000` on the reversed input takes 1.8 s per run. The whole grid is capped
  at a few seconds per cell on purpose, so the experiment stays runnable in a
  lab session.
