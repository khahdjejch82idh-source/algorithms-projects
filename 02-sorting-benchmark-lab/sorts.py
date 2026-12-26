"""Four ways to sort a list, written to be compared fairly.

All four functions take a list and return a sorted list.  ``insertion_sort``,
``quick_sort`` and ``builtin_sort`` sort the list they are given; ``merge_sort``
returns a new list because the merge step needs a second buffer anyway.  Each
caller passes a fresh copy of the input, so that difference never shows up in
the timings.

The implementations are deliberately plain: no comparison counters, no debug
hooks, no special cases beyond what the algorithm itself needs.  Instrumentation
would slow the code down and distort the very numbers we are measuring.
"""

from __future__ import annotations

from typing import List


def insertion_sort(a: List) -> List:
    """Insertion sort, in place.

    O(n) on already-sorted input, O(n^2) on reversed input, O(n^2) on average.
    """
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key
    return a


def merge_sort(a: List) -> List:
    """Top-down merge sort; returns a new list, leaves ``a`` untouched.

    Theta(n log n) comparisons on every input, O(n) extra memory.
    """
    if len(a) <= 1:
        return list(a)
    mid = len(a) // 2
    left = merge_sort(a[:mid])
    right = merge_sort(a[mid:])
    return _merge(left, right)


def _merge(left: List, right: List) -> List:
    out = []
    append = out.append
    i = j = 0
    n_left, n_right = len(left), len(right)
    while i < n_left and j < n_right:
        if left[i] <= right[j]:
            append(left[i])
            i += 1
        else:
            append(right[j])
            j += 1
    if i < n_left:
        out.extend(left[i:])
    if j < n_right:
        out.extend(right[j:])
    return out


def quick_sort(a: List) -> List:
    """Quicksort, in place, with a median-of-three pivot.

    Two details keep it safe on the adversarial inputs this lab uses:

    * median-of-three pivot selection avoids the classic O(n^2) blow-up on
      already-sorted and reverse-sorted input;
    * the smaller side is sorted first and the larger side is handled by
      looping, so the explicit stack never grows past O(log n) and Python's
      recursion limit is never involved.

    Average Theta(n log n); worst case O(n^2) still exists for crafted input.
    """
    stack = [(0, len(a) - 1)]
    while stack:
        lo, hi = stack.pop()
        while lo < hi:
            mid = (lo + hi) // 2
            # Order a[lo] <= a[mid] <= a[hi], then use the middle value as pivot.
            if a[mid] < a[lo]:
                a[lo], a[mid] = a[mid], a[lo]
            if a[hi] < a[lo]:
                a[lo], a[hi] = a[hi], a[lo]
            if a[hi] < a[mid]:
                a[mid], a[hi] = a[hi], a[mid]
            pivot = a[mid]

            i, j = lo, hi
            while i <= j:
                while a[i] < pivot:
                    i += 1
                while a[j] > pivot:
                    j -= 1
                if i <= j:
                    a[i], a[j] = a[j], a[i]
                    i += 1
                    j -= 1

            # Now a[lo..j] <= pivot <= a[i..hi].  Push the larger side, loop on
            # the smaller one, so the stack stays O(log n) deep.
            if j - lo < hi - i:
                stack.append((lo, j))
                lo = i
            else:
                stack.append((i, hi))
                hi = j
    return a


def builtin_sort(a: List) -> List:
    """``sorted()``: Timsort, written in C, the practical baseline."""
    return sorted(a)


# Registry used by benchmark.py and by the tests.
SORTS = {
    "insertion": insertion_sort,
    "merge": merge_sort,
    "quick": quick_sort,
    "builtin": builtin_sort,
}
