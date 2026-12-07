"""The Build team's sample outputs, run through OUR contract and guardrails."""
import glob
import json
import os
import unittest

import contract
import guardrails
import orchestrator

HERE = os.path.join(os.path.dirname(__file__), "fixtures", "builder")
SPEC = {"id": "NP-101-T1", "title": "x", "acceptance": ["WHEN a THE SYSTEM SHALL b"]}


def load(*parts):
    with open(os.path.join(HERE, *parts), encoding="utf-8") as f:
        return f.read()


class BuilderResultFixtureTests(unittest.TestCase):
    def test_every_sample_result_passes_our_contract(self):
        files = sorted(glob.glob(os.path.join(HERE, "outputs", "*.json")))
        self.assertEqual(len(files), 4)
        for path in files:
            with open(path, encoding="utf-8") as f:
                result = json.load(f)
            task = contract.make_task(result["run_id"], result["task_id"], "builder", "NP-101", SPEC,
                                      {"branch": "feature/np-101", "base": "main"}, orchestrator.CONSTRAINTS,
                                      orchestrator.AGENT_BUDGETS["builder"])
            with self.subTest(os.path.basename(path)):
                self.assertTrue(contract.validate_result(result, task))


class BuilderCheckReportTests(unittest.TestCase):
    def test_their_passing_report_is_accepted(self):
        self.assertEqual(guardrails.check_report_problems(load("artifacts", "run-0007", "t-003", "checks.json")), [])

    def test_their_failing_report_is_rejected(self):
        problems = guardrails.check_report_problems(load("artifacts", "run-0007", "t-004", "checks.json"))
        self.assertTrue(any("pytest -q" in p for p in problems))
        self.assertTrue(any("overall_outcome" in p for p in problems))

    def test_our_own_shape_still_works(self):
        self.assertEqual(guardrails.check_report_problems(json.dumps(
            {"commands": [{"command": "x", "status": "passed"}]})), [])
        self.assertTrue(guardrails.check_report_problems(json.dumps(
            {"commands": [{"command": "x", "status": "not_run"}]})))

    def test_not_run_never_counts_as_passed_in_their_shape(self):
        self.assertTrue(guardrails.check_report_problems(json.dumps(
            {"overall_outcome": "passed", "checks": [{"command": "x", "outcome": "not_run"}]})))

    def test_overall_failed_wins_over_listed_passes(self):
        self.assertTrue(guardrails.check_report_problems(json.dumps(
            {"overall_outcome": "failed", "checks": [{"command": "x", "outcome": "passed"}]})))

    def test_garbage_is_rejected(self):
        for bad in ("not json", "[]", "{}", json.dumps({"checks": []})):
            with self.subTest(bad):
                self.assertTrue(guardrails.check_report_problems(bad))


if __name__ == "__main__":
    unittest.main()