"""Insertion sort, instrumented.

Insertion sort builds a sorted prefix one element at a time: it takes the next
element ("the key"), shifts every larger element of the sorted prefix one slot
to the right, and drops the key into the hole that is left.

The implementation returns a sorted *copy* of the input, so the same input array
can be reused for every algorithm in an experiment, and it counts comparisons
and element writes so the cost can be measured.
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Tuple

from sortstats import SortStats


def insertion_sort(
    data: Iterable, stats: Optional[SortStats] = None
) -> Tuple[List, SortStats]:
    """Sort ``data`` with insertion sort.

    Parameters
    ----------
    data:
        Any iterable of mutually comparable values.
    stats:
        Optional counter object to reuse.  It is reset before the run, so the
        caller can keep one object alive across many runs without allocating.

    Returns
    -------
    (sorted_list, stats)
        A new list holding the sorted values, and the counters for this run.
        The input itself is never modified.
    """
    a = list(data)
    if stats is None:
        stats = SortStats()
    else:
        stats.reset()

    for i in range(1, len(a)):
        key = a[i]
        j = i - 1
        while j >= 0:
            stats.comparisons += 1
            if a[j] <= key:
                break
            a[j + 1] = a[j]
            stats.shifts += 1
            j -= 1
        a[j + 1] = key
        stats.shifts += 1

    return a, stats


def is_sorted(data: Iterable) -> bool:
    """True when ``data`` is in non-decreasing order."""
    a = list(data)
    return all(a[i] <= a[i + 1] for i in range(len(a) - 1))
