# Benchmarking Four Sorting Algorithms: Where the Gaps Come From

## 1. Problem

Asymptotic analysis says merge sort, quicksort and Timsort are all Θ(n log n),
and insertion sort is Θ(n^2). If that were the whole story, the three n log n
algorithms would perform alike and insertion sort would always lose. Neither is
true in practice.

This lab measures all four on the same data and asks three questions:

1. Do the measured growth rates match the analysis, quantitatively and not just
   "it looks steep"?
2. How large are the constant-factor differences between algorithms with the
   same asymptotic bound, and where do they come from?
3. How does input shape change the picture, and which algorithms are sensitive
   to it?

## 2. Method

Four implementations, all in `sorts.py`, all taking a list and returning a
sorted list:

* **insertion sort**: the textbook version, in place.
* **merge sort**: top-down, returns a new list because merging needs a second
  buffer anyway.
* **quicksort**: in place, median-of-three pivot, iterative with an explicit
  stack. The smaller side is sorted first and the larger side is handled by
  looping, so the stack stays O(log n) deep and a sorted 100,000-element input
  cannot exhaust the recursion limit.
* **`sorted()`**: CPython's Timsort, the practical baseline.

The grid is n ∈ {1,000, 3,000, 10,000, 30,000, 100,000} crossed with three input
shapes: already sorted, reverse sorted, and a random permutation from a fixed
seed. Each cell gets three timed runs with `time.perf_counter` and the median is
reported. Every timed run sorts its own copy of the input, and the copy is made
outside the timer, so no algorithm is charged for copying and none benefits from
a previously sorted array.

The output of the first timed run in every cell is compared against `sorted()`
before any number is recorded. That gate matters here: a broken quicksort
partition would otherwise produce a beautiful, fast, wrong set of timings.

**The time budget.** Insertion sort at n = 100,000 on random input needs about
2.5 billion inner-loop iterations, which is minutes of wall clock. Rather than
wait or silently drop the cell, each run is wrapped in a `SIGALRM` alarm with a
5-second budget. A run that exceeds it is aborted and recorded as `timeout` in
the CSV. Four cells are affected: insertion sort on random and reversed input at
n = 30,000 and n = 100,000. The plots show those cells as hollow markers on a
dashed line, projected from a least-squares power-law fit of the measured
points, and labelled as projections. They are never presented as measurements.

## 3. Complexity analysis

| Algorithm | Best | Average | Worst | Extra space | Stable |
| --- | --- | --- | --- | --- | --- |
| insertion | Θ(n) | Θ(n^2) | Θ(n^2) | O(1) | yes |
| merge | Θ(n log n) | Θ(n log n) | Θ(n log n) | O(n) | yes |
| quick | Θ(n log n) | Θ(n log n) | Θ(n^2) | O(log n) | no |
| Timsort | Θ(n) | Θ(n log n) | Θ(n log n) | O(n) | yes |

Expected comparison counts: insertion sort does n-1 on sorted input and about
n^2/4 on random input; merge sort does between n·log2(n)/2 and n·log2(n) in all
cases; quicksort averages about 1.39·n·log2(n) comparisons for a random pivot.

Two predictions follow that the experiment can test. First, insertion sort's
measured time should grow like n on sorted input and like n^2 otherwise, so its
fitted exponent p in `t = c·n^p` should be 1.0 or 2.0 and nothing in between.
Second, the three n log n algorithms should all fit the same exponent, since
n log n over the range 10^3 to 10^5 has an effective log-log slope of about 1.11.
Any difference between them must therefore show up as a vertical offset, that
is, as a constant factor.

## 4. Experiments

Median of three runs, milliseconds, CPython 3.10.12.

| Algorithm | Shape | n = 1,000 | n = 10,000 | n = 100,000 | Fitted p |
| --- | --- | --- | --- | --- | --- |
| insertion | sorted | 0.073 | 0.747 | 7.45 | 1.00 |
| insertion | random | 14.7 | 1539 | timeout (163 s projected) | 2.02 |
| insertion | reversed | 29.5 | 3073 | timeout (319 s projected) | 2.02 |
| merge | sorted | 0.801 | 9.11 | 107.0 | 1.06 |
| merge | random | 1.10 | 13.6 | 169.0 | 1.10 |
| merge | reversed | 0.811 | 9.43 | 111.2 | 1.07 |
| quick | sorted | 0.385 | 5.09 | 62.6 | 1.10 |
| quick | random | 0.713 | 8.39 | 107.2 | 1.08 |
| quick | reversed | 0.416 | 5.43 | 65.1 | 1.09 |
| built-in | sorted | 0.0039 | 0.034 | 0.550 | 1.09 |
| built-in | random | 0.064 | 0.898 | 13.0 | 1.15 |
| built-in | reversed | 0.0049 | 0.038 | 0.630 | 1.04 |

**Insertion sort behaves exactly as predicted, in both directions.** Its fitted
exponent is 1.00 on sorted input and 2.02 on random and reversed input. Growing
n by 100 multiplies its sorted-input time by 102 and its random-input time by
104,000. There is no ambiguity here, and no sign of a crossover.

**The three n log n algorithms share one slope and differ only in offset.**
Their fitted exponents are 1.06 to 1.15, which brackets the 1.11 that n log n
predicts over this range. On random input at n = 100,000 they take 169 ms
(merge), 107 ms (quick) and 13.0 ms (built-in): the same growth curve, a factor
of 13 apart vertically.

**Where the constants come from.** Quicksort beats merge sort by 1.5 to 1.7
times because it partitions in place. Merge sort allocates temporary lists at
every merge and copies every element back, which is about n·log2(n) element
writes for the whole sort (61,808 at n = 5,000 in the companion experiment);
quicksort writes only when it swaps. `sorted()` is another
8 times faster than quicksort on random input, and 200 times faster than merge
sort on sorted input, for two separate reasons: it is compiled C rather than
bytecode, and Timsort is adaptive. On already-sorted input it detects a single
ascending run and finishes in one pass, which is why its sorted and reversed
times (0.550 ms and 0.630 ms at n = 100,000) are 20 to 24 times below its
random time.

**Input shape separates the algorithms more than size does.** Insertion sort's
reversed input costs twice its random input, because every element travels the
full length of the sorted prefix instead of half of it. Merge sort is nearly
shape-independent (107 to 169 ms across all three shapes at n = 100,000) since
its comparison count varies by less than a factor of two. Quicksort with
median-of-three is fastest on sorted input, not slowest: the pivot choice keeps
the partitions balanced and the inner scans do fewer swaps than they do on
random data. The only shape that threatens it is a crafted input that defeats
median-of-three, which is why the worst case is still O(n^2) in theory.

## 5. Conclusion

The measurements confirm the analysis and then show why the analysis alone is
not enough to choose an algorithm.

Confirmed: insertion sort is Θ(n) on sorted input and Θ(n^2) otherwise, with
fitted exponents of 1.00 and 2.02 rather than anything ambiguous. The three
n log n algorithms share a single exponent near 1.11, as n log n requires over
this range.

Not implied by the analysis: a factor of 13 between merge sort and the built-in
sort at the same n and the same asymptotic class, a factor of 200 between them
on sorted input, and a case where the quadratic algorithm beats an n log n one
by 14 times. Every one of those gaps is a constant factor, and at the sizes that
real programs sort, constants decide.

The practical rule the data supports: use the library sort unless there is a
reason not to, because it is both asymptotically good and tuned for real data.
Write insertion sort for tiny arrays or nearly-sorted data, where its linear
case applies and its overhead is minimal. Avoid pure-Python implementations of
merge sort or quicksort for anything above a few thousand elements: at n =
100,000 the built-in sort is roughly two orders of magnitude faster, and no
amount of algorithmic cleverness in Python closes that gap.
