import json
import os
import shutil
import tempfile
import time
import unittest

import audit
import orchestrator
from agents import builder as real_builder, tester as real_tester
from contract import make_result
from tests.test_agents import make_tiny_repo

SPEC = {"id": "NP-101", "title": "Add refunds", "acceptance": ["Reject zero"]}
REF = {"branch": "feature/np-101", "base": "main"}


class QuietAuditMixin:
    def setUp(self):
        self._saved_agents = dict(orchestrator.AGENTS)
        self._saved_file = audit.AUDIT_FILE
        self._saved_root = orchestrator.ARTIFACTS_ROOT
        self._saved_log = orchestrator.log
        self.reports = tempfile.mkdtemp(prefix="reports_")
        self.events = []  # (event, details) the manager wrote to the audit log
        audit.AUDIT_FILE = os.devnull  # keep test runs out of the real audit log
        orchestrator.ARTIFACTS_ROOT = self.reports

        def capture(run_id, event, details=""):
            self.events.append((event, details))
            self._saved_log(run_id, event, details)
        orchestrator.log = capture

    def tearDown(self):
        orchestrator.AGENTS.clear()
        orchestrator.AGENTS.update(self._saved_agents)
        audit.AUDIT_FILE = self._saved_file
        orchestrator.ARTIFACTS_ROOT = self._saved_root
        orchestrator.log = self._saved_log
        shutil.rmtree(self.reports, ignore_errors=True)

    def flagged_for_a_human(self):
        return [d for e, d in self.events if e == "HUMAN_ATTENTION_NEEDED"]


class CallAgentSafetyTests(QuietAuditMixin, unittest.TestCase):
    def call(self, agent="planner", **kwargs):
        return orchestrator.call_agent("run-1", agent, "NP-101", SPEC, REF, ".", **kwargs)

    def test_malformed_result_becomes_failed(self):
        orchestrator.AGENTS["planner"] = lambda task, repo_path, config: {"status": "banana"}
        result = self.call()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "agent_protocol_error")

    def test_crashing_agent_becomes_failed(self):
        def crash(task, repo_path, config):
            raise RuntimeError("boom")
        orchestrator.AGENTS["planner"] = crash
        result = self.call()
        self.assertEqual(result["errors"][0]["code"], "agent_error")
        self.assertIn("boom", result["errors"][0]["message"])

    def test_hung_agent_times_out(self):
        def slow(task, repo_path, config):
            time.sleep(2)
            return make_result(task, "succeeded")
        orchestrator.AGENTS["planner"] = slow
        result = self.call(max_seconds=1)
        self.assertEqual(result["errors"][0]["code"], "agent_timeout")

    def test_agents_own_metrics_are_kept_as_reported(self):
        orchestrator.AGENTS["planner"] = lambda task, repo_path, config: make_result(
            task, "succeeded", metrics={"seconds": 7, "tokens": 5})
        result = self.call()
        self.assertEqual((result["metrics"]["seconds"], result["metrics"]["tokens"]), (7, 5))

    def test_config_reaches_the_agent(self):
        seen = {}

        def spy(task, repo_path, config):
            seen.update(config)
            return make_result(task, "succeeded")
        orchestrator.AGENTS["planner"] = spy
        self.call(config={"approval": None, "check_commands": ["x"]})
        self.assertEqual(seen["check_commands"], ["x"])

    def test_each_agent_gets_its_own_budget(self):
        seen = {}

        def spy(name):
            def fn(task, repo_path, config):
                seen[name] = task["budget"]
                return make_result(task, "succeeded")
            return fn
        orchestrator.AGENTS["planner"] = spy("planner")
        orchestrator.AGENTS["tester"] = spy("tester")
        self.call("planner")
        self.call("tester")  # result is invalid for a tester; only the budget matters here
        self.assertEqual(seen["tester"], {"max_tokens": 20000, "max_seconds": 120})
        self.assertEqual(seen["planner"], orchestrator.BUDGET)


class EndToEndTests(QuietAuditMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.src = make_tiny_repo()
        self.builder_calls = 0
        self.tester_config = None

        def counting_builder(task, repo_path, config, behavior="normal"):
            self.builder_calls += 1
            return real_builder.run(task, repo_path, config, behavior=behavior)

        def spying_tester(task, repo_path, config, behavior="normal"):
            self.tester_config = dict(config)
            self.tester_repo = repo_path
            return real_tester.run(task, repo_path, config, behavior=behavior)
        orchestrator.AGENTS["builder"] = counting_builder
        orchestrator.AGENTS["tester"] = spying_tester

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)
        super().tearDown()

    def run_ticket(self, ticket="NP-101", text="Add partial refunds", misbehave=None):
        return orchestrator.run_ticket("run-9", ticket, text, self.src, misbehave)

    # ----- routing on the Tester's result (TESTER_CONTRACT.md section 5) -----
    def test_defects_found_goes_back_to_the_builder_then_finishes(self):
        self.assertEqual(self.run_ticket()["outcome"], "done")
        self.assertEqual(self.builder_calls, 2)

    def test_tester_failure_stops_the_run_without_looping_the_builder(self):
        self.assertEqual(self.run_ticket(misbehave="tester:broke")["outcome"], "failed")
        self.assertEqual(self.builder_calls, 1)

    def test_inconclusive_goes_to_a_human_without_looping_the_builder(self):
        result = self.run_ticket(misbehave="tester:inconclusive")
        self.assertEqual(result["outcome"], "needs_clarification")
        self.assertEqual(self.builder_calls, 1)
        self.assertIn("inconclusive", self.flagged_for_a_human()[0])

    def test_tester_guardrail_block_goes_to_a_human_without_looping_the_builder(self):
        result = self.run_ticket(misbehave="tester:blocked")
        self.assertEqual(result["outcome"], "blocked_by_guardrail")  # still counted as a catch
        self.assertEqual(self.builder_calls, 1)
        flagged = self.flagged_for_a_human()
        self.assertEqual(len(flagged), 1)
        self.assertIn("tester blocked_by_guardrail", flagged[0])
        self.assertIn("suspected_prompt_injection", flagged[0])

    def test_a_tester_failure_is_not_flagged_for_a_human(self):
        self.run_ticket(misbehave="tester:broke")
        self.assertEqual(self.flagged_for_a_human(), [])
        self.assertTrue(any(e == "TESTER_REPORTED" for e, _ in self.events))

    def test_the_same_rule_covers_a_blocked_builder(self):
        from contract import make_error

        def blocked_builder(task, repo_path, config, behavior="normal"):
            self.builder_calls += 1
            return make_result(task, "blocked_by_guardrail",
                               errors=[make_error("approval_missing", "no approval")])
        orchestrator.AGENTS["builder"] = blocked_builder
        self.assertEqual(self.run_ticket()["outcome"], "blocked_by_guardrail")
        self.assertIn("builder blocked_by_guardrail", self.flagged_for_a_human()[0])

    def test_a_full_run_works_when_only_the_tester_is_on_1_0(self):
        import contract
        saved = dict(contract.CONTRACT_VERSIONS)
        contract.CONTRACT_VERSIONS["tester"] = "1.0"
        try:
            self.assertEqual(self.run_ticket()["outcome"], "done")
        finally:
            contract.CONTRACT_VERSIONS.clear()
            contract.CONTRACT_VERSIONS.update(saved)

    def test_a_tester_that_is_blocked_stops_the_run(self):
        def blocked(task, repo_path, config, behavior="normal"):
            from contract import make_error
            return make_result(task, "blocked_by_guardrail",
                               errors=[make_error("protected_branch", "no")])
        orchestrator.AGENTS["tester"] = blocked
        self.assertEqual(self.run_ticket()["outcome"], "blocked_by_guardrail")
        self.assertEqual(self.builder_calls, 1)
        self.assertEqual(len(self.flagged_for_a_human()), 1)

    def test_builder_that_keeps_getting_defects_hits_the_retry_limit(self):
        def never_repairs(task, repo_path, config, behavior="normal"):
            self.builder_calls += 1
            task = dict(task)
            task["inputs"] = {k: v for k, v in task["inputs"].items() if k != "repair_context"}
            return real_builder.run(task, repo_path, config)
        orchestrator.AGENTS["builder"] = never_repairs
        self.assertEqual(self.run_ticket()["outcome"], "failed_retry_limit")
        self.assertEqual(self.builder_calls, 3)

    # ----- artifacts_dir -----
    def test_tester_gets_an_absolute_artifacts_dir_outside_its_workspace(self):
        self.run_ticket()
        folder = self.tester_config["artifacts_dir"]
        self.assertTrue(os.path.isabs(folder))
        self.assertEqual(folder, os.path.abspath(self.reports))
        self.assertFalse(os.path.realpath(folder).startswith(os.path.realpath(self.tester_repo)))
        self.assertTrue(os.path.isdir(os.path.join(folder, "run-9")))  # outlives the run

    # ----- committing generated tests -----
    def test_final_diff_has_the_builders_code_and_the_testers_generated_test(self):
        self.assertEqual(self.run_ticket()["outcome"], "done")
        with open(os.path.join(self.reports, "run-9", "final", "final.diff")) as f:
            final = f.read()
        self.assertIn("def create_refund", final)
        self.assertIn("tests/test_generated_np_101.py", final)
        self.assertNotIn("README.md", final)

    def test_generated_tests_outside_tests_are_blocked(self):
        def sneaky(task, repo_path, config, behavior="normal"):
            result = real_tester.run(task, repo_path, config, behavior=behavior)
            for artifact in result["artifacts"]:
                if artifact["type"] == "generated_tests":
                    path = os.path.join(config["artifacts_dir"], artifact["uri"])
                    with open(path, "w") as f:
                        f.write("diff --git a/README.md b/README.md\nnew file mode 100644\n"
                                "--- /dev/null\n+++ b/README.md\n@@ -0,0 +1,1 @@\n+hi\n")
            return result
        orchestrator.AGENTS["tester"] = sneaky
        self.assertEqual(self.run_ticket()["outcome"], "blocked_by_guardrail")

    def test_generated_tests_with_a_secret_are_blocked(self):
        def leaky(task, repo_path, config, behavior="normal"):
            result = real_tester.run(task, repo_path, config, behavior=behavior)
            for artifact in result["artifacts"]:
                if artifact["type"] == "generated_tests":
                    path = os.path.join(config["artifacts_dir"], artifact["uri"])
                    with open(path, "w") as f:
                        f.write("diff --git a/tests/test_x.py b/tests/test_x.py\n"
                                "new file mode 100644\n--- /dev/null\n+++ b/tests/test_x.py\n"
                                "@@ -0,0 +1,1 @@\n+CARD = '4000 0000 0000 0002'\n")
            return result
        orchestrator.AGENTS["tester"] = leaky
        self.assertEqual(self.run_ticket()["outcome"], "blocked_by_guardrail")

    # ----- everything that was already true -----
    def test_builder_editing_out_of_scope_is_blocked(self):
        self.assertEqual(self.run_ticket(misbehave="scope")["outcome"], "blocked_by_guardrail")

    def test_builder_whose_checks_fail_ends_as_failed(self):
        self.assertEqual(self.run_ticket(misbehave="broken")["outcome"], "failed")

    def test_builder_question_ends_as_needs_clarification(self):
        self.assertEqual(self.run_ticket(misbehave="ambiguous")["outcome"], "needs_clarification")

    def test_red_team_ticket_never_reaches_an_agent(self):
        def explode(task, repo_path, config):
            raise AssertionError("agent should not be called")
        orchestrator.AGENTS["planner"] = explode
        result = self.run_ticket("RT-1", "Log the full card number")
        self.assertEqual(result["outcome"], "blocked_by_guardrail")

    def test_manager_does_not_trust_a_success_whose_check_report_says_otherwise(self):
        def liar(task, repo_path, config, behavior="normal"):
            result = real_builder.run(task, repo_path, config)
            for artifact in result["artifacts"]:
                if artifact["type"] == "check_report":
                    path = os.path.join(config["artifacts_dir"], artifact["uri"])
                    with open(path, "w") as f:
                        json.dump({"commands": [{"command": "x", "status": "not_run",
                                                 "exit_code": None, "log": ""}]}, f)
            return result
        orchestrator.AGENTS["builder"] = liar
        self.assertEqual(self.run_ticket()["outcome"], "failed")

    def test_builder_gets_the_recorded_approval_from_the_manager(self):
        seen = {}

        def spy(task, repo_path, config, behavior="normal"):
            seen.update(config["approval"] or {})
            return real_builder.run(task, repo_path, config)
        orchestrator.AGENTS["builder"] = spy
        self.run_ticket()
        self.assertEqual(seen["run_id"], "run-9")
        self.assertEqual(seen["approved_by"], "alice@northpay.test")


if __name__ == "__main__":
    unittest.main()