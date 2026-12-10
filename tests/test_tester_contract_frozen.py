"""The Tester part of the contract: the lock, the sample-message checks, and per-agent versions.

After the freeze (v1.0, end of Sprint 1), a failure in FrozenSurfaceTests means someone changed the
agreed Tester contract. That needs an RFC and an ADR on both sides: see docs/contract-freeze.md.
"""
import copy
import glob
import json
import os
import unittest

import contract
from contract import ContractError, make_result, make_task, validate_result, validate_task
from orchestrator import route_tester

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures", "tester")
SNAPSHOT = os.path.join(HERE, "frozen", "tester_contract.json")

CHANGED_MESSAGE = """
The Tester part of the contract no longer matches the agreed snapshot.
  * Before the freeze: update the snapshot with `python -m tests.update_frozen_snapshot` and tell Team 3.
  * After the freeze: this needs an RFC and an ADR on both sides (Team 3 and Team 4).
    Put their links in the same pull request, then update the snapshot.
See docs/contract-freeze.md."""


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fixture_paths(folder, pattern="*.json"):
    return sorted(glob.glob(os.path.join(FIXTURES, folder, pattern)))


class FrozenSurfaceTests(unittest.TestCase):
    def test_tester_contract_matches_the_agreed_snapshot(self):
        self.assertEqual(contract.tester_contract_surface(), load(SNAPSHOT), CHANGED_MESSAGE)

    def test_the_snapshot_covers_the_things_other_teams_rely_on(self):
        agreed = load(SNAPSHOT)
        self.assertEqual(agreed["type"], "verify_change")
        self.assertEqual(agreed["output_keys"], ["defects", "summary", "tests_run"])
        self.assertEqual(agreed["error_code_that_triggers_a_builder_retry"], "defects_found")
        self.assertEqual(agreed["severities"], ["critical", "high", "low", "medium"])


class TesterSampleMessageTests(unittest.TestCase):
    """Team 3's own sample messages, checked against OUR validators."""

    @classmethod
    def setUpClass(cls):
        cls.valid_task = load(os.path.join(FIXTURES, "input", "valid_np101_verify.json"))

    def test_the_valid_sample_is_accepted(self):
        self.assertTrue(validate_task(copy.deepcopy(self.valid_task)))

    def test_every_invalid_sample_is_rejected(self):
        paths = fixture_paths("input", "invalid_*.json")
        self.assertGreaterEqual(len(paths), 18)
        for path in paths:
            with self.subTest(sample=os.path.basename(path)):
                with self.assertRaises(ContractError):
                    validate_task(load(path))

    def task_for(self, result):
        task = copy.deepcopy(self.valid_task)
        task["run_id"], task["task_id"] = result["run_id"], result["task_id"]
        return task

    def test_every_output_sample_is_accepted(self):
        paths = fixture_paths("output")
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            with self.subTest(sample=os.path.basename(path)):
                result = load(path)
                self.assertTrue(validate_result(result, self.task_for(result)))

    def test_every_output_sample_is_routed_as_agreed(self):
        expected = {
            "succeeded.json": "commit",
            "failed_defects_found.json": "retry_builder",
            "failed_commit_mismatch.json": "stop",
            "blocked_by_guardrail.json": "human",
            "needs_clarification.json": "human",
            "needs_clarification_inconclusive.json": "human",
        }
        for name, route in expected.items():
            with self.subTest(sample=name):
                self.assertEqual(route_tester(load(os.path.join(FIXTURES, "output", name))), route)

    def test_a_new_blocked_code_such_as_unapproved_dependency_goes_to_a_human(self):
        result = load(os.path.join(FIXTURES, "output", "blocked_by_guardrail.json"))
        result["errors"] = [{"code": "unapproved_dependency",
                             "message": "the change imports 'requests', which is not on the approved list"}]
        self.assertEqual(route_tester(result), "human")

    def test_a_bug_report_is_never_routed_to_the_merge_gate(self):
        for path in fixture_paths("output"):
            result = load(path)
            if result["errors"] and result["errors"][0]["code"] == "defects_found":
                self.assertNotEqual(route_tester(result), "commit")


class PerAgentVersionTests(unittest.TestCase):
    """The Tester can freeze at 1.0 while the Planner and Builder stay at 0.1."""

    def setUp(self):
        self._saved = dict(contract.CONTRACT_VERSIONS)

    def tearDown(self):
        contract.CONTRACT_VERSIONS.clear()
        contract.CONTRACT_VERSIONS.update(self._saved)

    @staticmethod
    def new_task(agent):
        spec = {"id": "NP-101", "title": "Add refunds", "acceptance": ["Reject zero"]}
        return make_task("run-1", "t-1", agent, "NP-101", spec,
                         {"branch": "feature/np-101", "base": "main"},
                         {"max_iterations": 3, "no_new_dependencies": True,
                          "allowed_paths": ["app.py", "tests/"]},
                         {"max_tokens": 20000, "max_seconds": 120},
                         ticket={"ticket_id": "NP-101", "title": "Add refunds"})

    def test_each_agent_starts_at_its_own_version(self):
        contract.CONTRACT_VERSIONS["tester"] = "1.0"
        self.assertEqual(self.new_task("tester")["contract_version"], "1.0")
        self.assertEqual(self.new_task("planner")["contract_version"], "0.1")
        self.assertEqual(self.new_task("builder")["contract_version"], "0.1")

    def test_a_task_with_the_old_version_is_rejected_after_the_bump(self):
        task = self.new_task("tester")
        contract.CONTRACT_VERSIONS["tester"] = "1.0"
        with self.assertRaises(ContractError):
            validate_task(task)

    def test_a_result_echoes_the_version_of_its_task(self):
        contract.CONTRACT_VERSIONS["tester"] = "1.0"
        task = self.new_task("tester")
        result = make_result(task, "failed",
                             errors=[contract.make_error("test_generation_failed", "x")])
        self.assertEqual(result["contract_version"], "1.0")
        self.assertTrue(validate_result(result, task))
        result["contract_version"] = "0.1"
        with self.assertRaises(ContractError):
            validate_result(result, task)

    def test_the_bump_changes_the_frozen_snapshot_on_purpose(self):
        contract.CONTRACT_VERSIONS["tester"] = "1.0"
        self.assertNotEqual(contract.tester_contract_surface(), load(SNAPSHOT))


if __name__ == "__main__":
    unittest.main()