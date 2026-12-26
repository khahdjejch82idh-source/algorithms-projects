# Course Planner - Report

**Course:** CS314 Design and Analysis of Algorithms
**Project:** 04 - Course Planner

## 1. Problem

A university catalogue lists courses, each with a credit value and a set of
prerequisites. A student wants to know in which semester each course can be
taken so that

1. every prerequisite is completed in an earlier semester,
2. no semester carries more credits than a chosen cap,
3. the number of semesters is as small as the two rules allow.

The prerequisite relation is a directed graph `G = (V, E)`: a vertex is a
course and an edge `u -> v` means `u` is a prerequisite of `v`. Rule 1 is
exactly the requirement that the courses be listed in topological order, and
it is satisfiable only when `G` is acyclic. When the catalogue contains a
cycle - a data-entry mistake that happens in real registries - the tool has to
say which courses form the loop, not merely that one exists.

## 2. Method

**Topological sort, Kahn's algorithm.** Compute the in-degree of every vertex
(its number of prerequisites) and place the vertices with in-degree zero in a
ready set. Repeatedly remove a ready vertex, append it to the output and
decrement the in-degree of its successors, adding any that reach zero. If the
output is shorter than `V`, the vertices with a positive in-degree left over
are on or behind a cycle; a DFS restricted to those vertices recovers one
concrete cycle for the error message. A min-heap keyed by course code makes
the ready set deterministic, so the same catalogue always produces the same
plan.

**Topological sort, DFS.** Colour every vertex white, then run an iterative
depth-first search: grey means "on the current stack", black means "finished".
A grey neighbour is a back edge and therefore a cycle, and the slice of the
stack from that neighbour onwards is the cycle itself. Vertices are appended
in post-order and the list is reversed at the end. The two implementations
share no code, so comparing them is a genuine cross-check.

**Semester assignment.** Given a topological order, a single pass computes the
layer of each course, `layer[v] = 1 + max(layer[u])` over its prerequisites,
with 1 for a course that has none. Courses in the same layer are mutually
independent, so they may be split across consecutive semesters when the credit
cap would be exceeded; a course is never placed earlier than its layer or
earlier than `layer` plus one past the latest semester already used by any of
its prerequisites. Within a layer, heavier courses are placed first because
they are the ones that fail to fit later.

**Verification.** `check_plan()` recomputes placement from the produced plan
and re-checks the three rules independently of the code that built the plan.
The CLI runs it and returns exit status 1 when anything fails, which is what
makes the tool safe to use in a script.

## 3. Complexity analysis

Let `V` be the number of courses and `E` the number of prerequisite edges.

| Step | Time | Space |
|---|---|---|
| Build the graph | O(V + E) | O(V + E) |
| Kahn (with heap) | O(V + E + V log V) | O(V) |
| DFS post-order | O(V + E) | O(V) |
| Layers | O(V + E) | O(V) |
| Packing | O(V log V) for the sorts inside each layer | O(V) |
| Cycle search after Kahn | O(V + E) | O(V) |
| **Whole pipeline** | **O(V + E + V log V)** | **O(V + E)** |

The heap costs `V log V` on top of the linear traversal; without it, Kahn is
`O(V + E)` and the order simply depends on insertion order. Since the heap
only ever holds at most `V` vertices, the space bound is unchanged. For a
course catalogue - tens to a few thousand vertices - the difference between
`O(V + E)` and `O(V + E + V log V)` is invisible, and a deterministic order is
worth more to a student than the last constant factor.

## 4. Experiments

`experiments/run_experiments.py` builds random DAGs with `E ≈ 2V` (an edge
always points from a lower index to a higher one, which guarantees acyclicity),
times each stage as the median of five runs, and asserts the properties the
report relies on: the order is a permutation of the vertices, every
prerequisite precedes its dependants, the DFS order contains the same vertices,
and the plan passes `check_plan()`.

| V | E | Kahn (ms) | DFS (ms) | Layers (ms) | Plan (ms) |
|---|---|---|---|---|---|
| 100 | 200 | 0.036 | 0.055 | 0.022 | 0.165 |
| 250 | 500 | 0.098 | 0.137 | 0.051 | 0.406 |
| 500 | 1 000 | 0.205 | 0.293 | 0.107 | 0.842 |
| 1 000 | 2 000 | 0.415 | 0.526 | 0.209 | 1.851 |
| 2 000 | 4 000 | 0.858 | 1.000 | 0.414 | 4.051 |
| 4 000 | 8 000 | 1.808 | 2.101 | 0.894 | 10.399 |

Doubling `V` roughly doubles the time, so the measured growth is linear in
`V + E` as predicted. DFS is 15-55 % slower than Kahn here, which is the
cost of the Python-level frame stack used to avoid recursion-depth limits.
The full plan is roughly six times the cost of a bare sort: it sorts each
layer and, in this generator, produces very long chains (up to 395 layers for
4 000 vertices), so many small semesters are packed.

Timings come from one machine and move by a few percent between runs; the
committed `results/scaling.csv` is the run quoted here.

The sample catalogue with the default cap produces six semesters (6, 9, 4, 10,
6, 3 credits, 38 in total). Lowering the cap to 12 does not change the count
because the bottleneck is the prerequisite chain CS101 -> CS102 -> CS201 ->
CS301 -> CS499, which forces at least five semesters on its own.

## 5. Conclusion

Topological sorting solves the prerequisite problem directly, and the two
implementations agree on every instance tested. Kahn's algorithm is the better
default: linear without the heap, and with a heap it gives a stable, readable
plan. Cycle detection is not a side effect but a feature - reporting
`CS301 -> CS401 -> CS301` is far more useful than "invalid input", and it is
what turns a crash into a fixable data error. The credit cap is handled by
layering plus greedy packing, which is optimal for the chain-structured
catalogues that occur in practice but not in general: a cap-aware assignment
could in principle be solved exactly as a flow problem, which is beyond the
scope of this project and unnecessary for real catalogues.

The main limitation is that the plan ignores term availability (courses offered
only in one semester) and student load preferences beyond the credit cap. Those
would be natural extensions: term availability adds a constraint per course and
turns the packing step into a constrained scheduling problem.
