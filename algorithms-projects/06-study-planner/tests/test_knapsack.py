"""Unit tests for the 0/1 knapsack study planner."""

import io
import json
import os
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from studyplanner.cli import main
from studyplanner.knapsack import (
    Item,
    brute_force,
    compare,
    format_plan,
    greedy_by_ratio,
    greedy_by_value,
    solve_dp,
)

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "topics.json")


def items(*pairs):
    return [Item(name=f"t{index}", hours=h, marks=v) for index, (h, v) in enumerate(pairs)]


class KnownInstanceTests(unittest.TestCase):
    def test_classic_counterexample_where_greedy_loses(self):
        # Capacity 10, three topics with equal marks per hour: greedy takes the
        # 6-hour topic first and cannot fill the rest; the optimum is 5 + 5.
        instance = [Item("A", 6, 6), Item("B", 5, 5), Item("C", 5, 5)]
        self.assertEqual(solve_dp(instance, 10).value, 10)
        self.assertEqual(greedy_by_ratio(instance, 10).value, 6)

    def test_textbook_instance(self):
        # (hours, marks): (1,1) (3,4) (4,5) (5,7), budget 7 -> 3 + 4 hours, 9 marks
        instance = items((1, 1), (3, 4), (4, 5), (5, 7))
        plan = solve_dp(instance, 7)
        self.assertEqual(plan.value, 9)
        self.assertEqual(plan.hours, 7)
        self.assertEqual(sorted(plan.names), ["t1", "t2"])

    def test_single_topic_that_fits(self):
        plan = solve_dp(items((3, 10)), 5)
        self.assertEqual((plan.value, plan.hours), (10, 3))

    def test_single_topic_that_does_not_fit(self):
        plan = solve_dp(items((9, 10)), 5)
        self.assertEqual((plan.value, plan.hours, plan.selected), (0, 0, []))

    def test_zero_budget(self):
        self.assertEqual(solve_dp(items((1, 5), (2, 6)), 0).value, 0)

    def test_empty_topic_list(self):
        self.assertEqual(solve_dp([], 10).value, 0)

    def test_everything_fits(self):
        instance = items((2, 5), (3, 6), (1, 2))
        plan = solve_dp(instance, 100)
        self.assertEqual(plan.value, 13)
        self.assertEqual(plan.hours, 6)

    def test_duplicate_topics_are_treated_independently(self):
        instance = [Item("same", 2, 3), Item("same", 2, 3)]
        plan = solve_dp(instance, 4)
        self.assertEqual(plan.value, 6)
        self.assertEqual(len(plan.selected), 2)

    def test_one_hour_per_mark_versus_many_hours(self):
        # The greedy-by-value baseline grabs the 20-mark topic and wastes the budget.
        instance = [Item("big", 10, 20), Item("small1", 3, 9), Item("small2", 3, 9),
                    Item("small3", 3, 9)]
        self.assertEqual(solve_dp(instance, 10).value, 27)
        self.assertEqual(greedy_by_value(instance, 10).value, 20)


class PropertyTests(unittest.TestCase):
    def test_dp_matches_brute_force_on_random_instances(self):
        rng = random.Random(7)
        for trial in range(40):
            count = rng.randint(1, 10)
            instance = [
                Item(f"i{index}", rng.randint(1, 8), rng.randint(1, 20))
                for index in range(count)
            ]
            budget = rng.randint(0, 20)
            self.assertEqual(
                solve_dp(instance, budget).value,
                brute_force(instance, budget).value,
                f"trial {trial}: {instance} budget {budget}",
            )

    def test_dp_plan_is_feasible_and_consistent(self):
        rng = random.Random(11)
        for _ in range(20):
            instance = [
                Item(f"i{index}", rng.randint(1, 10), rng.randint(1, 25))
                for index in range(rng.randint(1, 15))
            ]
            budget = rng.randint(1, 30)
            plan = solve_dp(instance, budget)
            self.assertLessEqual(plan.hours, budget)
            self.assertEqual(plan.hours, sum(item.hours for item in plan.selected))
            self.assertEqual(plan.value, sum(item.marks for item in plan.selected))
            self.assertEqual(len(plan.selected), len({id(i) for i in plan.selected}))

    def test_no_topic_is_used_twice(self):
        instance = items((2, 5), (2, 5), (2, 5))
        plan = solve_dp(instance, 4)
        self.assertEqual(len(plan.selected), 2)

    def test_greedy_never_exceeds_the_budget(self):
        rng = random.Random(3)
        for _ in range(20):
            instance = [
                Item(f"i{index}", rng.randint(1, 12), rng.randint(1, 30))
                for index in range(rng.randint(1, 12))
            ]
            budget = rng.randint(0, 25)
            for solver in (greedy_by_ratio, greedy_by_value):
                plan = solver(instance, budget)
                self.assertLessEqual(plan.hours, budget)
                self.assertEqual(plan.hours, sum(item.hours for item in plan.selected))

    def test_greedy_is_never_better_than_the_optimum(self):
        rng = random.Random(5)
        for _ in range(30):
            instance = [
                Item(f"i{index}", rng.randint(1, 10), rng.randint(1, 20))
                for index in range(rng.randint(1, 12))
            ]
            budget = rng.randint(0, 25)
            optimal = solve_dp(instance, budget).value
            self.assertLessEqual(greedy_by_ratio(instance, budget).value, optimal)
            self.assertLessEqual(greedy_by_value(instance, budget).value, optimal)

    def test_negative_budget_is_rejected(self):
        with self.assertRaises(ValueError):
            solve_dp(items((1, 1)), -1)

    def test_zero_hour_topic_is_rejected(self):
        with self.assertRaises(ValueError):
            solve_dp(items((0, 5)), 10)

    def test_negative_marks_are_rejected(self):
        with self.assertRaises(ValueError):
            solve_dp([Item("bad", 2, -1)], 10)


class ComparisonTests(unittest.TestCase):
    def test_compare_reports_both_baselines(self):
        instance = [Item("A", 6, 6), Item("B", 5, 5), Item("C", 5, 5)]
        result = compare(instance, 10)
        self.assertEqual(result["optimal_value"], 10)
        self.assertEqual(result["greedy_ratio_value"], 6)
        self.assertFalse(result["greedy_is_optimal"])
        self.assertEqual(result["gap_ratio"], 4)

    def test_compare_flags_agreement(self):
        instance = items((1, 10), (2, 1))
        self.assertTrue(compare(instance, 3)["greedy_is_optimal"])

    def test_format_plan_mentions_totals(self):
        text = format_plan(solve_dp(items((2, 5)), 4), 4)
        self.assertIn("5 marks in 2 of 4 hours", text)

    def test_real_catalogue_is_solvable(self):
        from studyplanner.knapsack import load_topics

        topics = load_topics(DATA)
        self.assertEqual(len(topics), 12)
        plan = solve_dp(topics, 20)
        self.assertLessEqual(plan.hours, 20)
        self.assertGreater(plan.value, 0)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_default_run_prints_both_plans(self):
        code, out, _ = self.run_cli(["--data", DATA, "--budget", "20"])
        self.assertEqual(code, 0)
        self.assertIn("dp:", out)
        self.assertIn("greedy-ratio:", out)
        self.assertIn("greedy-value:", out)

    def test_json_output_is_machine_readable(self):
        code, out, _ = self.run_cli(["--data", DATA, "--budget", "12", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["budget"], 12)
        self.assertIn("optimal", payload)
        self.assertLessEqual(sum(t["hours"] for t in payload["optimal"]["topics"]), 12)

    def test_verify_agrees_with_brute_force(self):
        code, out, _ = self.run_cli(["--data", DATA, "--budget", "15", "--verify"])
        self.assertEqual(code, 0)
        self.assertIn("verified against brute force", out)

    def test_missing_file_is_reported(self):
        code, _, err = self.run_cli(["--data", "/tmp/no-such-topics.json", "--budget", "5"])
        self.assertEqual(code, 2)
        self.assertIn("cannot load topics", err)

    def test_invalid_budget_is_reported(self):
        code, _, err = self.run_cli(["--data", DATA, "--budget", "-3"])
        self.assertEqual(code, 2)
        self.assertIn("budget", err)

    def test_temporary_instance_through_the_cli(self):
        payload = {"topics": [
            {"name": "A", "hours": 6, "marks": 6},
            {"name": "B", "hours": 5, "marks": 5},
            {"name": "C", "hours": 5, "marks": 5},
        ]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(payload, handle)
            path = handle.name
        try:
            code, out, _ = self.run_cli(["--data", path, "--budget", "10", "--json"])
            self.assertEqual(code, 0)
            result = json.loads(out)
            self.assertEqual(result["optimal"]["value"], 10)
            self.assertEqual(result["greedy_ratio"]["value"], 6)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
