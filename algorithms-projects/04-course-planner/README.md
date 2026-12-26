# 04 - Course Planner

A small command line tool that turns a university course catalogue with
prerequisites into a semester-by-semester study plan. It is the course
project for the graph part of CS314 (Design and Analysis of Algorithms).

## What it does

* Reads a catalogue of courses from JSON (code, name, credits, prerequisites).
* Builds a directed graph: an edge `u -> v` means "`u` must be taken before `v`".
* Computes a topological order with **two** independent algorithms:
  * **Kahn's algorithm** - repeatedly remove a course with no remaining
    prerequisites, using a min-heap as the ready set so the output is stable.
  * **DFS post-order** - colouring with white/grey/black vertices, appending
    a vertex when its subtree is finished and reversing the list.
* Detects cycles. Both sorts raise `CycleError` carrying the actual loop
  (for example `CS301 -> CS401 -> CS301`), and `find_all_cycles()` can list
  every simple cycle in the graph.
* Assigns each course to the earliest semester allowed by its prerequisites,
  then packs courses into semesters under a credit cap.
* Verifies its own output: `check_plan()` re-checks prerequisites, coverage
  and the credit cap, and the CLI exits non-zero when either the graph or the
  plan is invalid.

## Layout

```
04-course-planner/
  courseplanner/graph.py     CourseGraph, CycleError, Kahn, DFS, cycle search
  courseplanner/planner.py   layering, semester packing, plan validation, text output
  courseplanner/cli.py       argparse front end
  data/courses.json          12-course sample catalogue (a valid DAG)
  data/cyclic.json           deliberately broken catalogue (used by tests and demo)
  tests/                     unit tests (unittest, no third-party dependency)
  experiments/run_experiments.py
  experiments/results/       scaling.csv, plan_cap18.csv, scaling.png, semester_load.png
```

## How to run

Requires Python 3.9 or newer. The algorithms and tests use the standard
library only; `matplotlib` is needed only to regenerate the plots.

```bash
python3 -m courseplanner.cli --data data/courses.json
python3 -m courseplanner.cli --data data/courses.json --max-credits 12
python3 -m courseplanner.cli --data data/courses.json --algorithm dfs --json
python3 -m courseplanner.cli --data data/cyclic.json --check   # exits 1, prints the cycle
python3 -m unittest discover -s tests -t . -v                  # 33 tests
python3 experiments/run_experiments.py                         # rewrites results/
```

`--check` validates the catalogue and the plan without printing the table;
`--json` prints the plan as JSON for scripting.

## What the results show

Sample catalogue (12 courses, 14 prerequisite edges, 38 credits) with the
default 18-credit cap:

| Semester | Credits | Courses |
|---|---|---|
| 1 | 6 | CS101, MATH101 |
| 2 | 9 | CS102, CS202, MATH201 |
| 3 | 4 | CS201 |
| 4 | 10 | CS301, CS302, CS310 |
| 5 | 6 | CS401, CS410 |
| 6 | 3 | CS499 |

No semester exceeds the cap and every prerequisite is scheduled strictly
earlier than the course that needs it (`check_plan` returns no problems).

Measured on random DAGs with about two edges per vertex (median of five runs,
`experiments/results/scaling.csv`): 4 000 courses and 8 000 edges sort in
about 1.8 ms with Kahn and 2.1 ms with DFS, and a full plan (layers plus
packing) takes about 10.4 ms. Time grows linearly with `V + E`, as the
complexity analysis predicts.

![scaling](experiments/results/scaling.png)

![semester load](experiments/results/semester_load.png)

## Notes

* The catalogue is validated when loaded: duplicate codes, unknown
  prerequisites and self-prerequisites are rejected with a clear message.
* Semester numbering is compacted, so an empty semester never appears.
* `--max-credits` below the largest single course still works: an oversized
  course is placed alone in its own semester rather than dropped.
