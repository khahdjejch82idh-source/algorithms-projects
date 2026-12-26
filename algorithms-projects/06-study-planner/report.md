# Study Planner - Report

**Course:** CS314 Design and Analysis of Algorithms
**Project:** 06 - Study Planner (0/1 knapsack)

## 1. Problem

A student has `W` hours left before an exam and a list of `n` topics. Topic
`i` costs `w_i` hours and is worth `v_i` marks. Because exam questions are
marked per topic, partial study of a topic is not worth partial marks: each
topic is either prepared or not. The goal is to choose the subset `S` with
`sum(w_i for i in S) <= W` that maximises `sum(v_i for i in S)`.

This is the 0/1 knapsack problem. The natural greedy rule - take topics in
order of marks per hour - is optimal when topics can be split (the fractional
knapsack) and is *not* optimal here. The project implements the exact DP, the
greedy baseline, a second weaker baseline, and a brute-force checker, and
measures where and by how much greedy fails.

## 2. Method

**Dynamic programming.** Let `dp[k][c]` be the best total marks obtainable
from the first `k` topics with capacity `c`. Either topic `k` is skipped, so
the value is `dp[k-1][c]`, or it is taken, so the value is
`dp[k-1][c - w_k] + v_k`. The table is filled row by row and the answer is
`dp[n][W]`. The implementation keeps a single array of length `W + 1` and
iterates capacity downwards, which guarantees each topic is used at most once,
and stores a bit matrix of "this update improved the row" flags so the chosen
set can be rebuilt by walking the flags backwards. Memory is therefore
`O(W)` for the values plus `n(W+1)` bits for reconstruction instead of a full
`n x W` table of integers.

**Greedy baseline.** Sort topics by `v_i / w_i` descending and take each one
that still fits. This is `O(n log n)`, trivially correct as a feasible
solution, and it is exactly the algorithm that solves the fractional version,
so it is the right thing to compare against.

**Second baseline.** Sort by `v_i` alone and take what fits. It is included
because it is the intuitive-but-wrong strategy: one heavy high-value topic can
consume the budget that four better topics needed.

**Brute force.** Enumerate all `2^n` subsets and keep the best feasible one.
Exponential, used only to validate the DP on small instances (the tests do it
on 40 random instances, `--verify` does it on the real catalogue).

## 3. Complexity analysis

| Solver | Time | Space |
|---|---|---|
| DP | `O(n W)` | `O(W)` values + `O(nW)` bits |
| Greedy by ratio | `O(n log n)` | `O(n)` |
| Greedy by value | `O(n log n)` | `O(n)` |
| Brute force | `O(2^n n)` | `O(n)` |

`W` here is the budget in whole hours, so the DP is pseudo-polynomial: it is
linear in the *numeric value* of the budget, not in its bit length. Doubling
the budget doubles the running time. That is why the exact algorithm is the
right choice for a study plan (a budget of a few hundred hours) and the wrong
choice for, say, a budget of 10^9 hours.

The greedy baselines are asymptotically much cheaper and always feasible, but
there is no constant-factor guarantee: for the 0/1 problem the ratio between
the optimum and the greedy result can be as bad as 2 (and the standard
example in this project reaches 10 versus 6).

## 4. Experiments

`experiments/run_experiments.py` runs four hand-built instances (including the
classic counterexample) and eight seeded random instances with 12 topics and a
24-hour budget, asserting for each one that brute force agrees with the DP, and
writing `results/instances.csv`.

| instance | n | W | DP | greedy/hour | greedy/value | gap/hour |
|---|---|---|---|---|---|---|
| classic_tie_break | 3 | 10 | 10 | 6 | 6 | 4 |
| value_trap | 4 | 10 | 27 | 27 | 20 | 0 |
| rounding_trap | 3 | 8 | 16 | 16 | 13 | 0 |
| everything_fits | 3 | 20 | 13 | 13 | 13 | 0 |
| random_seed1 | 12 | 24 | 127 | 127 | 127 | 0 |
| random_seed2 | 12 | 24 | 113 | 113 | 92 | 0 |
| random_seed3 | 12 | 24 | 87 | 87 | 77 | 0 |
| random_seed4 | 12 | 24 | 87 | 86 | 85 | 1 |
| random_seed5 | 12 | 24 | 101 | 101 | 101 | 0 |
| random_seed6 | 12 | 24 | 89 | 88 | 89 | 1 |
| random_seed7 | 12 | 24 | 107 | 107 | 107 | 0 |
| random_seed8 | 12 | 24 | 102 | 98 | 90 | 4 |

Greedy by marks per hour was suboptimal in 4 of 12 instances, greedy by marks
in 7 of 12. The worst case is the hand-built one: three topics of 5, 5 and 6
hours all worth 6, 5 and 5 marks respectively (one mark per hour each) with a
10-hour budget. Greedy takes the 6-hour topic first, cannot fit either 5-hour
topic afterwards, and ends with 6 marks while the optimum is 5 + 5 = 10 - a
40 % loss. Note seed6, where greedy by ratio loses by one mark while greedy by
value is accidentally optimal: neither heuristic dominates the other.

Timing (`results/scaling.csv`, median of five runs on one machine; timings
move by a few percent between runs) confirms the `O(nW)`
behaviour: the cost is proportional to the number of table cells.

| topics | budget | cells | DP ms | greedy ms | greedy/hour loss | greedy/value loss |
|---|---|---|---|---|---|---|
| 10 | 20 | 200 | 0.014 | 0.004 | 3.91 % | 3.02 % |
| 20 | 40 | 800 | 0.044 | 0.006 | 0.64 % | 4.20 % |
| 40 | 80 | 3 200 | 0.173 | 0.011 | 0.28 % | 5.07 % |
| 80 | 160 | 12 800 | 0.681 | 0.021 | 0.18 % | 6.28 % |
| 160 | 320 | 51 200 | 2.870 | 0.043 | 0.00 % | 7.24 % |
| 320 | 640 | 204 800 | 12.083 | 0.089 | 0.00 % | 7.79 % |

That is about 59 ns per table cell: multiplying the cells by four multiplies
the time by about four. Greedy is roughly 136 times faster at the largest size
and stays below 0.1 ms throughout, but it is the answer that can be wrong.

The quality columns average the loss over five seeds per size. They show two
different behaviours: the marks-per-hour heuristic gets relatively better as
instances grow (3.9 % loss on ten topics, effectively zero above 160), because
the rounding error of a single wrong choice is diluted by many choices; the
marks-only heuristic gets steadily worse (3.0 % to 7.8 %), because a bigger
instance offers more chances to spend the budget on one heavy topic.

## 5. Conclusion

The 0/1 knapsack DP is the right solver for this problem: it is exact, its
`O(nW)` cost is trivial for realistic study budgets (11 ms for 320 topics and
640 hours), and the one-dimensional table keeps memory small. Greedy by marks
per hour is a good heuristic - it was optimal in two thirds of the instances -
but it has no guarantee, and the classic counterexample loses 40 % of the
marks while looking perfectly reasonable. Greedy by marks alone is clearly
worse and should not be used.

The main limitation is the integer budget: the DP needs `W` to be a manageable
number. Two standard extensions would remove it: scaling hours to a coarser
grid (for example half-hour slots) with a small loss of accuracy, or a
branch-and-bound solver with a fractional-knapsack bound, which is exact and
usually fast on instances where the bound prunes well.
