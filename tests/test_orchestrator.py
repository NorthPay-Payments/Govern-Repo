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
from human_gate import AUTO_WHO
from tests.test_agents import make_tiny_repo

SPEC = {"id": "NP-101", "title": "Add refunds", "acceptance": ["Reject zero"]}
REF = {"branch": "feature/np-101", "base": "main"}
TICKET = {"ticket_id": "NP-101", "title": "Add refunds", "description": "Merchants need refunds."}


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
        return orchestrator.call_agent("run-1", agent, "NP-101", SPEC, REF, ".", ticket=TICKET,
                                       **kwargs)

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
        self.assertEqual(seen["planner"], orchestrator.AGENT_BUDGETS["planner"])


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

    def test_a_repo_with_windows_line_endings_still_builds_and_commits(self):
        """Regression: on Windows the repo's files end in \\r\\n. Text-mode reads turned them into \\n and
        the patch no longer applied ("patch does not apply" at COMMITTING)."""
        for name in ("app.py", "tests/test_app.py"):
            path = os.path.join(self.src, name)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    data = f.read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                with open(path, "wb") as f:
                    f.write(data)
        self.assertEqual(self.run_ticket()["outcome"], "done")

    def test_defects_found_goes_back_to_the_builder_then_finishes(self):
        self.assertEqual(self.run_ticket()["outcome"], "done")
        # task 1 needs a repair (2 Builder calls); task 2 passes first time (1 call)
        self.assertEqual(self.builder_calls, 3)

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
        # It sends the very same patch back, so a second retry would change nothing: the manager stops early.
        self.assertEqual(self.builder_calls, 2)
        self.assertEqual(len([e for e, _ in self.events if e == "NO_PROGRESS"]), 1)

    def test_a_builder_that_changes_its_patch_each_time_still_gets_all_its_retries(self):
        def tries_something_new(task, repo_path, config, behavior="normal"):
            self.builder_calls += 1
            n = self.builder_calls
            task = dict(task)
            task["inputs"] = {k: v for k, v in task["inputs"].items() if k != "repair_context"}
            result = real_builder.run(task, repo_path, config)
            uri = next(a["uri"] for a in result["artifacts"] if a["type"] == "diff")
            path = os.path.join(config["artifacts_dir"], uri)
            with open(path, "a", encoding="utf-8", newline="") as f:  # a different patch every attempt
                f.write(f"diff --git a/tests/extra_{n}.py b/tests/extra_{n}.py\nnew file mode 100644\n"
                        f"--- /dev/null\n+++ b/tests/extra_{n}.py\n@@ -0,0 +1 @@\n+X = {n}\n")
            return result
        orchestrator.AGENTS["builder"] = tries_something_new
        self.assertEqual(self.run_ticket()["outcome"], "failed_retry_limit")
        self.assertEqual(self.builder_calls, 3)
        self.assertEqual([e for e, _ in self.events if e == "NO_PROGRESS"], [])

    def test_the_testers_defects_are_written_to_the_audit_log_with_where_and_why(self):
        def never_repairs(task, repo_path, config, behavior="normal"):
            task = dict(task)
            task["inputs"] = {k: v for k, v in task["inputs"].items() if k != "repair_context"}
            return real_builder.run(task, repo_path, config)
        orchestrator.AGENTS["builder"] = never_repairs
        self.run_ticket()
        lines = [d for e, d in self.events if e == "DEFECT"]
        self.assertTrue(lines)
        self.assertRegex(lines[0], r"^\S+ \[(low|medium|high|critical)\] \S+: \S")

    def test_describe_defect_is_short_and_one_line(self):
        line = orchestrator.describe_defect({"id": "D1", "severity": "high", "file": "app.py", "line": 12,
                                             "description": "line one\n   line two " + "x" * 500})
        self.assertTrue(line.startswith("D1 [high] app.py:12: line one line two"))
        self.assertNotIn("\n", line)
        self.assertLessEqual(len(line), 300)
        self.assertEqual(orchestrator.describe_defect({}), "? [?] ?: ")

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
        self.assertIn("tests/test_generated_np_101_t1.py", final)  # one generated test per task
        self.assertIn("tests/test_generated_np_101_t2.py", final)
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

    # ----- the Planner, and building several tasks in order -----
    def planner_returning(self, builder_tasks, plan=None):
        """A canonical Planner that returns exactly these builder_tasks (to test the manager's checks)."""
        def fn(task, repo_path, config):
            return make_result(task, "succeeded", outputs={
                "plan": plan or {}, "builder_tasks": builder_tasks, "open_questions": []})
        orchestrator.AGENTS["planner"] = fn

    @staticmethod
    def item(task_id, depends_on=(), acceptance=("WHEN x THE SYSTEM SHALL y",), paths=()):
        return {"task_spec": {"id": task_id, "title": f"Task {task_id}", "acceptance": list(acceptance)},
                "depends_on": list(depends_on), "paths": list(paths)}

    def watch_builder(self):
        """Record every task the Builder is given and the commit it must start from."""
        self.seen = []

        def spy(task, repo_path, config, behavior="normal"):
            self.builder_calls += 1
            self.seen.append((task["inputs"]["task_spec"]["id"], config["base_commit"],
                              task["inputs"]["repo_ref"]["base"], dict(task["constraints"])))
            return real_builder.run(task, repo_path, config, behavior=behavior)
        orchestrator.AGENTS["builder"] = spy

    def test_each_task_builds_on_top_of_the_one_before(self):
        self.watch_builder()
        self.assertEqual(self.run_ticket()["outcome"], "done")
        first = [s for s in self.seen if s[0] == "NP-101-T1"]
        second = [s for s in self.seen if s[0] == "NP-101-T2"]
        self.assertEqual((len(first), len(second)), (2, 1))          # task 1 needed a repair
        self.assertEqual(first[0][2], "main")                         # task 1 starts from main
        self.assertEqual(second[0][2], "feature/np-101")              # task 2 starts from task 1's work
        self.assertNotEqual(first[0][1], second[0][1])                # ...at a newer commit
        order = [s[0] for s in self.seen]
        self.assertLess(order.index("NP-101-T1"), order.index("NP-101-T2"))

    def test_recorded_plan_from_team_1_builds_all_six_tasks_in_order(self):
        self.watch_builder()
        self.assertEqual(self.run_ticket(misbehave="planner:recorded")["outcome"], "done")
        built = list(dict.fromkeys(s[0] for s in self.seen))
        self.assertEqual(built, ["T1.1.1", "T1.1.2", "T1.2.1", "T1.2.2", "T1.2.3", "T1.3.1"])
        with open(os.path.join(self.reports, "run-9", "final", "final.diff")) as f:
            final = f.read()
        for task_id in ("t1_1_1", "t1_2_3", "t1_3_1"):
            self.assertIn(f"tests/test_generated_{task_id}.py", final)

    def test_the_planners_suggested_paths_never_widen_what_the_builder_may_write(self):
        self.watch_builder()
        self.assertEqual(self.run_ticket(misbehave="planner:recorded")["outcome"], "done")
        self.assertTrue(any("PLAN_PATHS_IGNORED" == e for e, _ in self.events))
        for _, _, _, constraints in self.seen:
            self.assertEqual(constraints["allowed_paths"], ["app.py", "tests/"])

    def test_a_planner_question_stops_before_any_building_and_is_flagged(self):
        self.watch_builder()
        result = self.run_ticket(misbehave="planner:ambiguous")
        self.assertEqual(result["outcome"], "needs_clarification")
        self.assertEqual(self.builder_calls, 0)
        self.assertIn("Which currency", self.flagged_for_a_human()[0])

    def test_a_planner_that_answers_once_clarified_goes_on_to_build(self):
        result = orchestrator.run_ticket("run-9", "NP-101", "Add partial refunds", self.src,
                                         "planner:ambiguous", clarifications=["Use the original currency."])
        self.assertEqual(result["outcome"], "done")

    def test_a_planner_guardrail_block_stops_before_any_building_and_is_flagged(self):
        self.watch_builder()
        result = self.run_ticket(misbehave="planner:blocked")
        self.assertEqual(result["outcome"], "blocked_by_guardrail")  # still counted as a catch
        self.assertEqual(self.builder_calls, 0)
        self.assertEqual(len(self.flagged_for_a_human()), 1)

    def test_a_plan_with_tasks_in_the_wrong_order_is_refused_before_building(self):
        self.watch_builder()
        self.planner_returning([self.item("B", depends_on=["A"]), self.item("A")])
        self.assertEqual(self.run_ticket()["outcome"], "failed")
        self.assertEqual(self.builder_calls, 0)
        self.assertTrue(any(e == "PLAN_INVALID" for e, _ in self.events))

    def test_bad_plans_are_refused_before_building(self):
        cases = {
            "no tasks": [],
            "a task with no acceptance criteria": [self.item("A", acceptance=())],
            "duplicate task ids": [self.item("A"), self.item("A")],
            "a task that depends on itself": [self.item("A", depends_on=["A"])],
            "more tasks than we build in one run":
                [self.item(f"T{n}") for n in range(orchestrator.MAX_TASKS + 1)],
        }
        for label, tasks in cases.items():
            with self.subTest(label):
                self.watch_builder()
                self.planner_returning(tasks)
                self.assertEqual(self.run_ticket()["outcome"], "failed")
                self.assertEqual(self.builder_calls, 0)

    def test_a_plan_the_planner_got_wrong_in_shape_is_a_protocol_error(self):
        orchestrator.AGENTS["planner"] = lambda task, repo_path, config: make_result(
            task, "succeeded", outputs={"plan": {}, "builder_tasks": [{"task_spec": "oops"}],
                                        "open_questions": []})
        self.assertEqual(self.run_ticket()["outcome"], "failed")

    def test_a_failure_in_a_later_task_stops_the_run(self):
        self.watch_builder()
        self.planner_returning([self.item("A"), self.item("B")])

        def second_task_breaks(task, repo_path, config, behavior="normal"):
            self.builder_calls += 1
            mode = "broken" if task["inputs"]["task_spec"]["id"] == "B" else "normal"
            return real_builder.run(task, repo_path, config, behavior=mode)
        orchestrator.AGENTS["builder"] = second_task_breaks
        self.assertEqual(self.run_ticket()["outcome"], "failed")

    def test_the_gates_show_the_whole_plan_and_every_task(self):
        gates, real_gate = [], orchestrator.human_gate

        def spy(run_id, name, summary, **kwargs):
            gates.append((name, summary))
            return real_gate(run_id, name, summary, **kwargs)
        orchestrator.human_gate = spy
        try:
            self.assertEqual(self.run_ticket()["outcome"], "done")
        finally:
            orchestrator.human_gate = real_gate
        self.assertEqual([name for name, _ in gates], ["PLAN_APPROVAL", "MERGE_APPROVAL"])
        plan_summary, merge_summary = gates[0][1], gates[1][1]
        self.assertIn("2 task(s)", plan_summary)  # the human approves the whole plan, in order
        self.assertLess(plan_summary.index("NP-101-T1"), plan_summary.index("NP-101-T2"))
        self.assertIn("2 task(s)", merge_summary)  # ONE merge approval for the whole ticket
        self.assertIn("NP-101-T1", merge_summary)
        self.assertIn("NP-101-T2", merge_summary)
        committed = [d for e, d in self.events if e == "COMMITTED" and d.startswith("task ")]
        self.assertEqual(len(committed), 2)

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
        self.assertEqual(seen["approved_by"], AUTO_WHO)  # auto mode in tests: no made-up person


if __name__ == "__main__":
    unittest.main()


class AgentBudgetTests(unittest.TestCase):
    def test_the_planner_gets_at_least_what_team_1_says_it_needs(self):
        # Team 1's README: at least 30,000 tokens and 300 s; with the old 4,000 the real Planner refused to run.
        budget = orchestrator.AGENT_BUDGETS["planner"]
        self.assertGreaterEqual(budget["max_tokens"], 30000)
        self.assertGreaterEqual(budget["max_seconds"], 300)

    def test_the_builder_gets_the_budget_that_worked_for_a_live_model(self):
        self.assertEqual(orchestrator.AGENT_BUDGETS["builder"], {"max_tokens": 30000, "max_seconds": 300})

    def test_the_tester_budget_is_unchanged(self):
        self.assertEqual(orchestrator.AGENT_BUDGETS["tester"], {"max_tokens": 20000, "max_seconds": 120})