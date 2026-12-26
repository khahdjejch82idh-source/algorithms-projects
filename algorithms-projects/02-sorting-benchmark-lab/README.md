# Sorting Benchmark Lab

Four ways to sort a Python list, measured against each other on the inputs that
separate them: insertion sort, merge sort, quicksort and Python's built-in
`sorted()` (Timsort). Sizes run from 1,000 to 100,000 elements on sorted,
reverse-sorted and random data, with repeats and a per-run time budget.

The point is not to find out which sort is fastest. It is to see where each
algorithm's cost comes from, and why the gaps are far larger than the
asymptotic analysis alone predicts.

## Files

| File | What it is |
| --- | --- |
| `sorts.py` | The four implementations, deliberately plain so the timings are not distorted. |
| `benchmark.py` | The measurement harness: grid, repeats, time budget, CSVs and plots. |
| `test_sorts.py` | 16 unit tests: correctness, edge cases, stability, and the shape-specific behaviour. |
| `results/results.csv` | One row per timed run (algorithm, shape, n, repetition, time, status). |
| `results/summary.csv` | One row per cell: median/min/max time, slowdown versus `sorted()`, time per element. |
| `results/time_vs_n_by_shape.png` | The main figure: one panel per input shape, all four algorithms. |
| `results/time_vs_n_by_algorithm.png` | One panel per algorithm, all three shapes. |
| `results/slowdown_vs_builtin.png` | How many times slower than `sorted()` each algorithm is. |
| `report.md` | Two-page write-up: problem, method, complexity, experiments, conclusion. |

## How to run

```bash
pip install -r requirements.txt

# unit tests (standard library only)
python -m unittest test_sorts -v

# the full grid: about 40 seconds
python benchmark.py

# a cheap version while iterating on the code
python benchmark.py --repeats 1 --timeout 1.0
```

`benchmark.py` rewrites `results/` every time it runs, so re-running it changes
the numbers in the CSVs and the plots. That is expected: they are measurements,
not fixtures.

## How the measurement works

* **Fresh copy per run.** Each timed run sorts its own copy of the input, and the
  copy is made outside the timer. No algorithm is charged for list copying, and
  no run benefits from a previously sorted array.
* **Repeats.** Three timed runs per cell, median reported. The median, not the
  mean, because one garbage-collection pause can double a single measurement.
* **Correctness gate.** The output of the first timed run is compared against
  `sorted()` before any number is recorded. A wrong implementation cannot
  produce a plausible-looking row.
* **Per-run budget.** A run that exceeds 5 seconds is aborted with a `SIGALRM`
  alarm and recorded as `timeout`. This is not a workaround: insertion sort at
  n = 100,000 needs about five minutes, and pretending otherwise would mean
  either waiting or silently dropping the cell.

## What the results show

Median times in milliseconds. `sorted()` is included as the practical baseline.

| Algorithm | Shape | n = 1,000 | n = 10,000 | n = 100,000 |
| --- | --- | --- | --- | --- |
| insertion | sorted | 0.073 | 0.747 | 7.45 |
| insertion | random | 14.7 | 1539 | over budget (about 163 s projected) |
| insertion | reversed | 29.5 | 3073 | over budget (about 319 s projected) |
| merge | sorted | 0.801 | 9.11 | 107.0 |
| merge | random | 1.10 | 13.6 | 169.0 |
| merge | reversed | 0.811 | 9.43 | 111.2 |
| quick | sorted | 0.385 | 5.09 | 62.6 |
| quick | random | 0.713 | 8.39 | 107.2 |
| quick | reversed | 0.416 | 5.43 | 65.1 |
| built-in | sorted | 0.0039 | 0.034 | 0.550 |
| built-in | random | 0.064 | 0.898 | 13.0 |
| built-in | reversed | 0.0049 | 0.038 | 0.630 |

Four findings, in the order the plots show them:

1. **The fitted growth exponents match the analysis.** Fitting `t = c·n^p` on
   log-log axes gives p = 1.00 for insertion sort on sorted input and p = 2.02
   on random and reversed input. The three n log n algorithms all land between
   1.06 and 1.15, which is what n log n looks like over a single decade.
2. **Insertion sort beats merge sort on sorted input at every size.** 7.45 ms
   against 107.0 ms at n = 100,000: 14 times faster. Quadratic does not always
   lose, it loses when the quadratic term is actually exercised.
3. **The gaps between the n log n algorithms come from constants, not growth.**
   Quicksort is 1.5 to 1.7 times faster than merge sort at every size, because
   it partitions in place instead of allocating and copying into a second
   buffer. `sorted()` is 8 to 13 times faster than those two on random input and
   100 to 200 times faster on sorted input. Two things explain it: Timsort is
   compiled C rather than bytecode, and it is adaptive, so on sorted input it
   finds one long run and finishes in a single pass while the others still do
   their full n log n work.
4. **The measured worst case is brutal.** Insertion sort on reversed input at
   n = 10,000 takes 3.07 seconds, which is 80,000 times the time `sorted()`
   needs for the same array.

## Reading the plots

All three figures use log-log axes, so the slope is the growth rate and the
vertical offset is the constant factor. `time_vs_n_by_shape.png` shows the
per-run budget as a dotted horizontal line and draws the four over-budget cells
as hollow markers on a dashed line, projected from a power-law fit of the
measured points. They are labelled as projections because they were not
measured; the fit is `t = c·n^2.02` for both shapes.

## Caveats

* One machine, one CPython build (3.10.12), one run. The slopes are portable,
  the absolute numbers are not.
* The implementations are plain Python. A C implementation of the same
  algorithms would be 50 to 100 times faster and would change the constants,
  though not the slopes.
* The input values are distinct integers 1..n. Real data has structure, and
  Timsort is specifically designed to exploit it, so the built-in's advantage on
  real data is usually larger than the random-input row suggests.
* Over-budget cells are reported as `timeout`, never as a guessed number. The
  projected values appear only in the plots and in this README, labelled as
  projections.
