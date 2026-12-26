"""Unit tests for semester layering, packing and plan validation."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from courseplanner.cli import main
from courseplanner.graph import CourseGraph, CycleError
from courseplanner.planner import build_plan, check_plan, format_plan, layers

CATALOGUE = os.path.join(os.path.dirname(__file__), "..", "data", "courses.json")
CYCLIC = os.path.join(os.path.dirname(__file__), "..", "data", "cyclic.json")


def load(path):
    with open(path, "r", encoding="utf-8") as handle:
        return CourseGraph(json.load(handle)["courses"])


class LayerTests(unittest.TestCase):
    def test_layers_follow_the_longest_prerequisite_chain(self):
        graph = CourseGraph(
            [
                {"code": "A", "name": "A", "credits": 3, "prerequisites": []},
                {"code": "B", "name": "B", "credits": 3, "prerequisites": ["A"]},
                {"code": "C", "name": "C", "credits": 3, "prerequisites": ["A"]},
                {"code": "D", "name": "D", "credits": 3, "prerequisites": ["B", "C"]},
            ]
        )
        self.assertEqual(layers(graph), {"A": 1, "B": 2, "C": 2, "D": 3})

    def test_layers_reject_a_cyclic_graph(self):
        graph = CourseGraph(
            [
                {"code": "A", "name": "A", "credits": 3, "prerequisites": ["B"]},
                {"code": "B", "name": "B", "credits": 3, "prerequisites": ["A"]},
            ]
        )
        with self.assertRaises(CycleError):
            layers(graph)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.graph = load(CATALOGUE)

    def test_plan_is_feasible(self):
        plan = build_plan(self.graph, max_credits=18)
        self.assertEqual(check_plan(self.graph, plan), [])

    def test_every_course_is_scheduled_once(self):
        plan = build_plan(self.graph)
        scheduled = [code for semester in plan.semesters for code in semester.courses]
        self.assertEqual(sorted(scheduled), sorted(self.graph.courses))
        self.assertEqual(len(scheduled), len(set(scheduled)))

    def test_prerequisites_come_strictly_earlier(self):
        plan = build_plan(self.graph, max_credits=12)
        semester_of = {
            code: semester.number
            for semester in plan.semesters
            for code in semester.courses
        }
        for code, record in self.graph.courses.items():
            for prereq in record["prerequisites"]:
                self.assertLess(semester_of[prereq], semester_of[code])

    def test_credit_cap_is_respected(self):
        for cap in (6, 9, 12, 18, 24):
            plan = build_plan(self.graph, max_credits=cap)
            for semester in plan.semesters:
                self.assertLessEqual(semester.credits, cap, f"cap {cap}")
            self.assertEqual(check_plan(self.graph, plan), [])

    def test_a_tighter_cap_never_uses_fewer_semesters(self):
        loose = build_plan(self.graph, max_credits=18)
        tight = build_plan(self.graph, max_credits=9)
        self.assertGreaterEqual(len(tight.semesters), len(loose.semesters))

    def test_total_credits_are_preserved(self):
        plan = build_plan(self.graph)
        expected = sum(record["credits"] for record in self.graph.courses.values())
        self.assertEqual(plan.total_credits, expected)
        self.assertEqual(sum(s.credits for s in plan.semesters), expected)

    def test_both_algorithms_give_feasible_plans(self):
        for algorithm in ("kahn", "dfs"):
            plan = build_plan(self.graph, max_credits=15, algorithm=algorithm)
            self.assertEqual(plan.algorithm, algorithm)
            self.assertEqual(check_plan(self.graph, plan), [])

    def test_cyclic_graph_cannot_be_planned(self):
        with self.assertRaises(CycleError):
            build_plan(load(CYCLIC))

    def test_unknown_algorithm_is_rejected(self):
        with self.assertRaises(ValueError):
            build_plan(self.graph, algorithm="bogus")

    def test_zero_credit_cap_is_rejected(self):
        with self.assertRaises(ValueError):
            build_plan(self.graph, max_credits=0)

    def test_format_plan_mentions_every_course(self):
        text = format_plan(self.graph, build_plan(self.graph))
        for code in self.graph.courses:
            self.assertIn(code, text)
        self.assertIn("semesters", text)


class CliTests(unittest.TestCase):
    def test_cli_prints_a_plan_and_exits_zero(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(["--data", CATALOGUE])
        self.assertEqual(code, 0)
        self.assertIn("CS499", buffer.getvalue())

    def test_cli_json_output_is_machine_readable(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            main(["--data", CATALOGUE, "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertIn("semesters", payload)
        self.assertEqual(payload["total_credits"], 38)

    def test_cli_check_reports_a_cycle_and_exits_one(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(["--data", CYCLIC, "--check"])
        self.assertEqual(code, 1)
        self.assertIn("INVALID", buffer.getvalue())
        self.assertIn("CS301", buffer.getvalue())

    def test_cli_reports_a_missing_file(self):
        import sys
        from contextlib import redirect_stderr

        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["--data", "/tmp/definitely-not-here.json"])
        self.assertEqual(code, 2)
        self.assertIn("cannot load catalogue", err.getvalue())

    def test_cli_accepts_a_temporary_catalogue(self):
        payload = {
            "courses": [
                {"code": "A", "name": "Alpha", "credits": 3, "prerequisites": []},
                {"code": "B", "name": "Beta", "credits": 3, "prerequisites": ["A"]},
            ]
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(payload, handle)
            path = handle.name
        try:
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(["--data", path, "--max-credits", "3"])
            self.assertEqual(code, 0)
            text = buffer.getvalue()
            self.assertIn("2 semesters", text)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
