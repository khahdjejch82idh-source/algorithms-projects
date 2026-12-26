"""Top-down merge sort, instrumented, used as the O(n log n) baseline.

Merge sort splits the list in half, sorts both halves recursively, and merges
the two sorted halves by repeatedly taking the smaller front element.  It is
stable, it always costs Theta(n log n) comparisons, and it needs O(n) extra
memory for the merge buffers.

The implementation returns a sorted *copy* of the input, mirroring
``insertion_sort`` so both can be timed the same way.
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Tuple

from sortstats import SortStats


def merge_sort(
    data: Iterable, stats: Optional[SortStats] = None
) -> Tuple[List, SortStats]:
    """Sort ``data`` with merge sort.

    Returns ``(sorted_list, stats)``; the input is never modified.
    """
    a = list(data)
    if stats is None:
        stats = SortStats()
    else:
        stats.reset()

    if len(a) > 1:
        _sort_range(a, 0, len(a), stats)
    return a, stats


def _sort_range(a: List, lo: int, hi: int, stats: SortStats) -> None:
    """Sort the half-open range ``a[lo:hi]`` in place."""
    if hi - lo < 2:
        return
    mid = (lo + hi) // 2
    _sort_range(a, lo, mid, stats)
    _sort_range(a, mid, hi, stats)
    _merge(a, lo, mid, hi, stats)


def _merge(a: List, lo: int, mid: int, hi: int, stats: SortStats) -> None:
    """Merge the sorted ranges ``a[lo:mid]`` and ``a[mid:hi]`` into ``a[lo:hi]``."""
    left = a[lo:mid]
    right = a[mid:hi]
    i = j = 0
    k = lo

    while i < len(left) and j < len(right):
        stats.comparisons += 1
        if left[i] <= right[j]:
            a[k] = left[i]
            i += 1
        else:
            a[k] = right[j]
            j += 1
        stats.shifts += 1
        k += 1

    while i < len(left):
        a[k] = left[i]
        i += 1
        k += 1
        stats.shifts += 1

    while j < len(right):
        a[k] = right[j]
        j += 1
        k += 1
        stats.shifts += 1
