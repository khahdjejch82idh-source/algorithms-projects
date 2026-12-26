# 06 - Study Planner (0/1 knapsack)

Given a list of exam topics, the hours each one needs and the marks it is
worth, and a total number of study hours available, pick the set of topics
that earns the most marks. Every topic is taken whole or skipped, which makes
this the 0/1 knapsack problem.

## What it does

* `solve_dp` - exact dynamic programming, `O(n * W)` time, `O(W)` memory with
  a one-dimensional table plus a bit matrix for reconstruction.
* `greedy_by_ratio` - sort by marks per hour and take what fits, `O(n log n)`.
  This is the baseline that is optimal for the *fractional* problem and the
  reason the 0/1 problem is interesting.
* `greedy_by_value` - sort by marks alone; a weaker baseline, kept because it
  is the mistake students actually make.
* `brute_force` - enumerates every subset; used by the tests and by
  `--verify` to prove the DP result on small instances.
* `compare` - runs all three on one instance and reports the gaps.

## Layout

```
06-study-planner/
  studyplanner/knapsack.py   Item, Plan, DP, two greedy baselines, brute force
  studyplanner/cli.py        command line front end
  data/topics.json           12 CS314 exam topics with hours and marks
  tests/                     27 unit tests (unittest)
  experiments/run_experiments.py
  experiments/results/       instances.csv, scaling.csv, catalogue_budget20.csv,
                             dp_vs_greedy.png, scaling.png
```

## How to run

Python 3.9+, standard library only; `matplotlib` only for the plots.

```bash
python3 -m studyplanner.cli --data data/topics.json --budget 20
python3 -m studyplanner.cli --data data/topics.json --budget 12 --json
python3 -m studyplanner.cli --data data/topics.json --budget 20 --verify
python3 -m unittest discover -s tests -t . -v      # 27 tests
python3 experiments/run_experiments.py            # rewrites results/
```

`--baseline ratio|value|both` selects which greedy plan is printed, and
`--verify` cross-checks the DP answer against brute force before printing it.

## What the results show

For the 12-topic catalogue with a 20-hour budget the exact solver earns 59
marks in 20 hours: divide and conquer (4 h, 12 marks), dynamic programming
(6 h, 18), graph traversal (3 h, 9), minimum spanning trees (2 h, 6) and
shortest paths (5 h, 14). Greedy by marks per hour finds the same set here;
greedy by marks alone reaches only 56, because it spends 6 hours on network
flow for 15 marks instead of on four better topics.

Across twelve instances (`experiments/results/instances.csv`), greedy by marks
per hour matched the optimum in 8 and lost in 4 - worst case 10 marks versus 6
on the classic counterexample (three topics, capacity 10). Greedy by marks
lost in 7 of the 12.

![DP vs greedy](experiments/results/dp_vs_greedy.png)

Running time grows with the size of the DP table: 204 800 table cells (320
topics, 640 hours) take about 12.1 ms, roughly 59 ns per cell, while greedy
takes 0.09 ms and is about 136 times faster but not always right. Averaged over
five seeds per size, greedy by marks per hour loses 3.9 % of the marks on ten
topics and effectively nothing above 160, while greedy by marks alone gets
steadily worse, from 3.0 % to 7.8 %.

![scaling](experiments/results/scaling.png)

## Notes

* Hours and marks are integers, so the DP is exact; fractional hours would
  need a scaled table or a different algorithm.
* Zero or negative hours are rejected instead of silently producing an
  infinite-value topic.
* Ties are broken deterministically, so the same instance always gives the
  same plan.
