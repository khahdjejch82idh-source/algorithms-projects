# Insertion Sort: Cost Analysis and a Comparison with Merge Sort

## 1. Problem

Insertion sort is taught as the O(n^2) sorting algorithm, but the constant in
front of that bound is not constant in practice: the algorithm's cost depends
entirely on how far each element has to travel. On input that is already sorted
it does one comparison per element; on input sorted in reverse it does the full
n(n-1)/2. The gap between those two cases is a factor of n/2.

This project measures that gap instead of asserting it. The questions are:

1. Do the measured comparison and write counts match the closed-form analysis?
2. Does the measured running time actually follow n and n^2 on the two extreme
   input shapes, and where does it sit in between?
3. Where is the crossover with an O(n log n) algorithm on the same inputs?

## 2. Method

`insertion_sort.py` implements the textbook algorithm with two counters attached
to the inner loop: `comparisons` for every `a[j] <= key` test, and `shifts` for
every element write, including the final placement of the key. `merge_sort.py`
implements top-down merge sort with the same interface, counting one comparison
per merge test and one write per element copied back from the temporary buffer.
Both return a sorted copy, so the same input array can be reused for every run
and the copying is never charged to the algorithm.

The experiment (`experiment.py`) runs a grid of twelve sizes (100 to 5000) times
three input shapes:

* **sorted**: `1, 2, ..., n`
* **reversed**: `n, n-1, ..., 1`
* **random**: a shuffled permutation, from a fixed seed so the run is repeatable

Each cell is timed three times with `time.perf_counter`, and the median is
reported. The median rather than the mean, because a single garbage-collection
pause would otherwise dominate a 15 microsecond measurement. Every timed cell is
also checked against Python's `sorted()` before its numbers are recorded, so a
broken run can never produce a plausible-looking row.

The counters come from one extra instrumented run per cell, kept out of the
timing loop on purpose: incrementing two integers inside the inner loop would
inflate the running time by roughly 20 percent.

## 3. Complexity analysis

**Insertion sort.** For element `i`, the inner loop runs once per element in the
sorted prefix that is larger than the key.

| Input | Comparisons | Writes | Time |
| --- | --- | --- | --- |
| sorted | n - 1 | n - 1 | Θ(n) |
| reversed | n(n-1)/2 | n(n-1)/2 + (n-1) | Θ(n^2) |
| random (average) | about n^2/4 | about n^2/4 | Θ(n^2) |

The algorithm is in place (O(1) extra memory) and stable.

**Merge sort.** Every level of the recursion merges n elements in total, and
there are log2(n) levels, so comparisons are between n·log2(n)/2 and n·log2(n)
in every case: best, average and worst are all Θ(n log n). Writes are fixed by
the shape of the recursion tree alone, `sum(hi - lo)` over all internal nodes,
which is 61,808 at n = 5000 no matter what the data looks like. Merge sort needs
O(n) extra memory for the merge buffers, and it is stable.

The prediction to test is therefore sharp: on sorted input the two algorithms
differ by a factor of log2(n)/2, and on reversed input insertion sort is worse
by a factor of about n/(2·log2(n)), which at n = 5000 is roughly 200.

## 4. Experiments

All figures come from `results/summary.csv`, produced on CPython 3.10.

| Algorithm | Shape | n = 100 | n = 1000 | n = 5000 | Comparisons at n = 5000 |
| --- | --- | --- | --- | --- | --- |
| insertion | sorted | 0.015 ms | 0.163 ms | 0.818 ms | 4,999 |
| insertion | random | 0.364 ms | 37.1 ms | 924.7 ms | 6,236,417 |
| insertion | reversed | 0.742 ms | 72.8 ms | 1840.9 ms | 12,497,500 |
| merge | sorted | 0.130 ms | 1.81 ms | 11.06 ms | 29,804 |
| merge | random | 0.147 ms | 2.14 ms | 13.26 ms | 55,226 |
| merge | reversed | 0.128 ms | 1.77 ms | 10.88 ms | 32,004 |

**Counts match the analysis exactly.** At n = 1000, sorted input gives 999
comparisons and 999 writes, and reversed input gives 499,500 comparisons, which
is exactly 1000·999/2. The unit tests assert both identities for fixed n, so the
instrumentation itself is under test, not just the sort.

**Times follow the predicted slopes.** Growing n by a factor of 50 multiplies
the sorted-input time by 55 (linear would predict 50) and the random-input time
by 2542 (quadratic would predict 2500). On the log-log plot the sorted curve is
parallel to the O(n) guide and the random curve is parallel to the O(n^2) guide;
the reversed curve has the O(n^2) slope and sits about 2x above the random curve,
which is the extra factor from every element travelling the full length of the
prefix.

**Merge sort is flat by comparison.** Its three shapes land within about a quarter of
each other at every size (10.9 ms to 13.3 ms at n = 5000), because its
comparison count barely depends on the input. The only visible shape effect is
the 55,226 versus 29,804 comparisons on random versus sorted input, and that
difference is invisible next to the 12.5 million comparisons insertion sort
needs on reversed input.

**The crossover is not where the asymptotics suggest.** Merge sort is already
faster on random input at n = 100 (0.147 ms against 0.364 ms), because n^2/4 =
2500 interpreted operations cost more than 540 merge comparisons in CPython. But
on sorted input insertion sort wins at every size tested, and at n = 5000 it is
13.5 times faster than merge sort (0.818 ms against 11.06 ms). The O(n log n)
algorithm pays its log factor even when the data is already in order; insertion
sort pays nothing.

## 5. Conclusion

The measurements agree with the analysis on the two points that matter. First,
insertion sort's cost is Θ(n) on sorted input and Θ(n^2) on reversed input, and
the measured comparison counts match the closed forms to the unit. Second, merge
sort's cost is insensitive to input shape while insertion sort's varies by a
factor of about 2000 over the same n, which is why an implementation that is
"O(n^2)" is not automatically the wrong choice.

The practical reading is that insertion sort is a good algorithm for small
arrays and for arrays that are almost sorted, and a bad one for large arbitrary
arrays. The measured crossover on random input, already below n = 100, is much
earlier than the asymptotic comparison suggests, and it is set by the cost of a
single operation rather than by the growth rate: at these sizes the constants
decide, and the slopes only decide who wins eventually.

A natural extension is to test that claim directly: hybrid sorts such as
Timsort switch to insertion sort below a threshold precisely because the
quadratic term has not yet overtaken the constant factor at that size.
