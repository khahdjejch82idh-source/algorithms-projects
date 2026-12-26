"""Operation counters shared by the sorting implementations in this project.

The point of the project is to study the *cost* of a sorting algorithm, so every
implementation reports how much work it did, not only whether the output is
sorted.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SortStats:
    """Counters for one run of a sorting algorithm.

    Attributes
    ----------
    comparisons:
        Number of pairwise element comparisons (``a[i] <= a[j]`` style tests).
    shifts:
        Number of element writes that move a value into a slot.  For insertion
        sort this is one write per shift plus one write that places the key; for
        merge sort it is one write per element copied back from a temporary
        buffer.  Copies into temporary buffers are not counted.
    """

    comparisons: int = 0
    shifts: int = 0

    def reset(self) -> None:
        """Set both counters back to zero."""
        self.comparisons = 0
        self.shifts = 0

    def as_tuple(self) -> tuple:
        return (self.comparisons, self.shifts)
