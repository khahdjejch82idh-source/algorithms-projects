"""Unit tests for the four sorts used in the benchmark lab.

Run with either::

    python -m unittest test_sorts -v
    python -m pytest test_sorts.py -v
"""

from __future__ import annotations

import itertools
import math
import random
import unittest

from sorts import SORTS, builtin_sort, insertion_sort, merge_sort, quick_sort


class Keyed:
    """Compares on ``key`` only, so a stable sort must keep equal keys in order."""

    __slots__ = ("key", "tag")

    def __init__(self, key: int, tag: str) -> None:
        self.key = key
        self.tag = tag

    def __lt__(self, other: "Keyed") -> bool:
        return self.key < other.key

    def __le__(self, other: "Keyed") -> bool:
        return self.key <= other.key

    def __gt__(self, other: "Keyed") -> bool:
        return self.key > other.key

    def __ge__(self, other: "Keyed") -> bool:
        return self.key >= other.key

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Keyed) and self.key == other.key


class CorrectnessTests(unittest.TestCase):
    def test_registry_is_complete(self) -> None:
        self.assertEqual(set(SORTS), {"insertion", "merge", "quick", "builtin"})

    def test_degenerate_inputs(self) -> None:
        for name, func in SORTS.items():
            for data in ([], [1], [2, 1], [1, 2], [3, 3, 3], [-1, -5, 0]):
                with self.subTest(sort=name, data=data):
                    self.assertEqual(func(list(data)), sorted(data))

    def test_every_permutation_of_five(self) -> None:
        for perm in itertools.permutations(range(5)):
            data = list(perm)
            expected = sorted(data)
            for name, func in SORTS.items():
                with self.subTest(sort=name, perm=perm):
                    self.assertEqual(func(list(data)), expected)

    def test_random_arrays_match_builtin(self) -> None:
        rng = random.Random(99)
        for trial in range(60):
            n = rng.randint(0, 200)
            data = [rng.randint(-1000, 1000) for _ in range(n)]
            expected = sorted(data)
            for name, func in SORTS.items():
                with self.subTest(trial=trial, sort=name):
                    self.assertEqual(func(list(data)), expected)

    def test_duplicates_and_many_equals(self) -> None:
        rng = random.Random(5)
        for n in (10, 100, 1000):
            data = [rng.choice([0, 1, 2]) for _ in range(n)]
            for name, func in SORTS.items():
                with self.subTest(n=n, sort=name):
                    self.assertEqual(func(list(data)), sorted(data))

    def test_floats_and_strings(self) -> None:
        self.assertEqual(quick_sort([2.5, -0.5, 3.25, 1.0]), [-0.5, 1.0, 2.5, 3.25])
        self.assertEqual(merge_sort(["pear", "apple", "fig"]), ["apple", "fig", "pear"])
        self.assertEqual(insertion_sort(["b", "a", "c"]), ["a", "b", "c"])


class ShapeTests(unittest.TestCase):
    """The shapes the benchmark uses must not break any implementation."""

    def test_already_sorted_10k(self) -> None:
        data = list(range(10_000))
        for name, func in SORTS.items():
            with self.subTest(sort=name):
                self.assertEqual(func(list(data)), data)

    def test_reverse_sorted_10k(self) -> None:
        data = list(range(10_000, 0, -1))
        for name, func in SORTS.items():
            with self.subTest(sort=name):
                self.assertEqual(func(list(data)), sorted(data))

    def test_quicksort_survives_sorted_input_without_deep_recursion(self) -> None:
        # Median-of-three plus looping on the larger side keeps the stack small;
        # a naive first-element Lomuto pivot would recurse 50_000 deep here.
        n = 50_000
        self.assertEqual(quick_sort(list(range(n))), list(range(n)))

    def test_organ_pipe_and_sawtooth(self) -> None:
        organ = list(range(500)) + list(range(500, 0, -1))
        saw = [i % 50 for i in range(2000)]
        for data in (organ, saw):
            for name, func in SORTS.items():
                with self.subTest(sort=name, kind=len(data)):
                    self.assertEqual(func(list(data)), sorted(data))


class InterfaceTests(unittest.TestCase):
    def test_merge_sort_returns_new_list(self) -> None:
        data = [3, 1, 2]
        out = merge_sort(data)
        self.assertEqual(data, [3, 1, 2], "merge_sort must not touch its input")
        self.assertEqual(out, [1, 2, 3])

    def test_in_place_sorts_sort_the_given_list(self) -> None:
        for func in (insertion_sort, quick_sort):
            data = [4, 2, 5, 1]
            out = func(data)
            with self.subTest(sort=func.__name__):
                self.assertIs(out, data)
                self.assertEqual(data, [1, 2, 4, 5])

    def test_builtin_returns_new_list(self) -> None:
        data = [2, 1]
        self.assertEqual(builtin_sort(data), [1, 2])
        self.assertEqual(data, [2, 1])

    def test_merge_sort_is_stable(self) -> None:
        data = [Keyed(k, f"t{i:02d}") for i, k in enumerate([2, 1, 2, 1, 3, 2, 1])]
        out = merge_sort(data)
        self.assertEqual([e.key for e in out], [1, 1, 1, 2, 2, 2, 3])
        for key in (1, 2, 3):
            tags = [e.tag for e in out if e.key == key]
            self.assertEqual(tags, sorted(tags))


class ComplexityTests(unittest.TestCase):
    """Sanity checks that the implementations behave as their analysis says."""

    def test_insertion_sort_linear_on_sorted_input(self) -> None:
        # Counting comparisons through a wrapper would distort timing; instead
        # check the structural claim: on sorted input the inner loop never runs.
        data = list(range(2000))
        calls = {"n": 0}

        class Probe:
            __slots__ = ("v",)

            def __init__(self, v):
                self.v = v

            def __gt__(self, other):
                calls["n"] += 1
                return self.v > other.v

            def __le__(self, other):
                calls["n"] += 1
                return self.v <= other.v

        insertion_sort([Probe(v) for v in data])
        self.assertEqual(calls["n"], len(data) - 1)

    def test_merge_sort_comparison_count_is_n_log_n(self) -> None:
        data = list(range(1024))
        random.Random(1).shuffle(data)
        counter = {"n": 0}

        class Probe:
            __slots__ = ("v",)

            def __init__(self, v):
                self.v = v

            def __le__(self, other):
                counter["n"] += 1
                return self.v <= other.v

        merge_sort([Probe(v) for v in data])
        n = len(data)
        self.assertGreaterEqual(counter["n"], 0.5 * n * math.log2(n))
        self.assertLessEqual(counter["n"], n * math.log2(n))


if __name__ == "__main__":
    unittest.main(verbosity=2)
