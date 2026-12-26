"""Unit tests for the prerequisite graph and both topological sorts."""

import unittest

from courseplanner.graph import CourseGraph, CycleError


def make_graph(edges):
    """Build a graph from {code: [prereqs]} keeping the codes sorted."""
    return CourseGraph(
        [
            {"code": code, "name": code, "credits": 3, "prerequisites": list(prereqs)}
            for code, prereqs in sorted(edges.items())
        ]
    )


VALID = {
    "CS101": [],
    "MATH101": [],
    "CS102": ["CS101"],
    "CS202": ["MATH101"],
    "CS201": ["CS102"],
    "CS301": ["CS201", "CS202"],
    "CS302": ["CS201"],
}


class ValidGraphTests(unittest.TestCase):
    def setUp(self):
        self.graph = make_graph(VALID)

    def assert_valid_order(self, order):
        self.assertEqual(len(order), len(VALID))
        self.assertEqual(set(order), set(VALID), "every course appears exactly once")
        position = {code: index for index, code in enumerate(order)}
        for code, prereqs in VALID.items():
            for prereq in prereqs:
                self.assertLess(
                    position[prereq],
                    position[code],
                    f"{prereq} must come before {code} in {order}",
                )

    def test_kahn_produces_a_valid_topological_order(self):
        self.assert_valid_order(self.graph.topological_sort_kahn())

    def test_dfs_produces_a_valid_topological_order(self):
        self.assert_valid_order(self.graph.topological_sort_dfs())

    def test_kahn_is_deterministic(self):
        order = self.graph.topological_sort_kahn()
        self.assertEqual(order[0], "CS101")
        self.assertEqual(self.graph.topological_sort_kahn(), order)

    def test_counts(self):
        self.assertEqual(self.graph.order, 7)
        self.assertEqual(self.graph.size, 6)
        self.assertEqual(self.graph.indegree()["CS301"], 2)

    def test_graph_is_acyclic(self):
        self.assertTrue(self.graph.is_acyclic())
        self.assertEqual(self.graph.find_all_cycles(), [])

    def test_isolated_course_is_reported_as_a_warning(self):
        graph = make_graph({"A": [], "B": ["A"], "C": []})
        self.assertTrue(any("C" in w for w in graph.validate()))

    def test_both_orders_agree_on_the_set_of_courses(self):
        self.assertEqual(
            sorted(self.graph.topological_sort_kahn()),
            sorted(self.graph.topological_sort_dfs()),
        )


class CyclicGraphTests(unittest.TestCase):
    def setUp(self):
        self.graph = make_graph(
            {
                "A": [],
                "B": ["A", "D"],
                "C": ["B"],
                "D": ["C"],
            }
        )

    def test_kahn_raises_and_reports_the_cycle(self):
        with self.assertRaises(CycleError) as caught:
            self.graph.topological_sort_kahn()
        cycle = caught.exception.cycle
        self.assertGreaterEqual(len(cycle), 3)
        self.assertEqual(cycle[0], cycle[-1], "the cycle is closed")
        self.assertEqual(set(cycle), {"B", "C", "D"})
        self.assertIn("cycle", str(caught.exception))

    def test_dfs_raises_and_reports_the_cycle(self):
        with self.assertRaises(CycleError) as caught:
            self.graph.topological_sort_dfs()
        cycle = caught.exception.cycle
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(set(cycle), {"B", "C", "D"})

    def test_two_vertex_cycle(self):
        graph = make_graph({"X": ["Y"], "Y": ["X"]})
        with self.assertRaises(CycleError) as caught:
            graph.topological_sort_kahn()
        self.assertEqual(caught.exception.cycle, ["X", "Y", "X"])

    def test_find_all_cycles_lists_each_cycle_once(self):
        cycles = self.graph.find_all_cycles()
        self.assertEqual(len(cycles), 1)
        self.assertEqual(cycles[0][0], cycles[0][-1])

    def test_is_acyclic_is_false(self):
        self.assertFalse(self.graph.is_acyclic())


class InvalidInputTests(unittest.TestCase):
    def test_unknown_prerequisite_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            make_graph({"A": ["MISSING"]})
        self.assertIn("unknown prerequisite", str(caught.exception))

    def test_duplicate_course_code_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            CourseGraph(
                [
                    {"code": "A", "name": "A", "credits": 3, "prerequisites": []},
                    {"code": "A", "name": "A again", "credits": 3, "prerequisites": []},
                ]
            )
        self.assertIn("duplicate", str(caught.exception))

    def test_self_prerequisite_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            make_graph({"A": ["A"]})
        self.assertIn("its own prerequisite", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
