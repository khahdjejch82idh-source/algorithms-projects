# Algorithms — Course Projects (CS314)

Six projects built around the topics of the Analysis of Algorithms course. Each folder is self-contained: source, unit tests, a two-page report, and the experiment artefacts (CSV + plots) that the report quotes.

| # | Project | Topic | Language |
|---|---------|-------|----------|
| 01 | [Insertion sort — empirical analysis](01-insertion-sort-analysis/) | Insertion sort, growth rates, O(n) vs O(n²) | Python |
| 02 | [Sorting benchmark lab](02-sorting-benchmark-lab/) | Divide and conquer, merge/quick vs insertion | Python |
| 03 | [Heap sort visualizer](03-heap-sort-visualizer/) | Heaps, heapify, heapsort | HTML + JavaScript |
| 04 | [Course planner](04-course-planner/) | Graphs, topological sort, cycle detection | Python |
| 05 | [Huffman compressor](05-huffman-compressor/) | Greedy, Huffman coding, compression | Python |
| 06 | [Study planner](06-study-planner/) | Dynamic programming, 0/1 knapsack vs greedy | Python |

## Running anything

Every Python project follows the same shape:

```bash
cd 04-course-planner
python3 -m unittest discover -s tests -t .   # tests (standard library only)
python3 -m courseplanner.cli --help          # the tool itself
python3 experiments/run_experiments.py       # regenerate the CSV + plots (needs matplotlib)
```

Project 03 is a single HTML file: open `index.html` in a browser. No build, no server.

The committed CSV and PNG files are the exact outputs the reports refer to. Re-running an experiment regenerates them, and the numbers move slightly — refresh the report text if you do.

## Notes

- Python 3.9+. Runtime is standard library only; matplotlib is needed only to regenerate plots.
- All timings come from one machine and one CPython build. The growth rates are the portable result, not the absolute milliseconds.
- Reports carry no student name or ID on purpose — add yours before submitting.
