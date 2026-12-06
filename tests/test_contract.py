import copy
import unittest
from contract import (ALLOWED_STATUSES, ContractError, find_artifact, make_error, make_result,
                      make_task, validate_result, validate_task)

SPEC = {"id": "NP-101", "title": "Validate refund requests", "acceptance": ["Reject zero"]}
REF = {"branch": "feature/np-101", "base": "main"}
CONSTRAINTS = {"max_iterations": 3, "no_new_dependencies": True, "allowed_paths": ["app.py"]}
BUDGET = {"max_tokens": 4000, "max_seconds": 180}
COMMIT = "0123456789abcdef0123456789abcdef01234567"
DEFECT = [{"id": "D1", "severity": "high", "description": "x"}]


TICKET = {"ticket_id": "NP-101", "title": "Add partial refunds",
          "description": "Merchants need to refund part of a captured payment."}


def new_task(agent="builder", repair=None):
    # the ticket is only used by the Planner; the others read the task_spec
    return make_task("run-1", "t-1", agent, "NP-101", SPEC, REF, CONSTRAINTS, BUDGET, repair,
                     ticket=TICKET)


def good_builder_result(task):
    return make_result(
        task, "succeeded",
        outputs={"branch": "feature/np-101", "commit": COMMIT, "summary": "done"},
        artifacts=[{"type": "diff", "uri": "artifacts/run-1/t-1/patch.diff"},
                   {"type": "check_report", "uri": "artifacts/run-1/t-1/checks.json"}])


def good_tester_result(task):
    return make_result(
        task, "succeeded",
        outputs={"tests_run": 9, "summary": "Verdict pass"},
        artifacts=[{"type": "test_report", "uri": "run-1/t-1/test_report.json"},
                   {"type": "defect_list", "uri": "run-1/t-1/defect_list.json"}])


def defect(severity="high"):
    return {"id": "D1", "severity": severity, "description": "[functional][AC1] x"}


# Copied from Team 2's BUILDER_CONTRACT.md
DOC_TASK = {
    "contract_version": "0.1", "run_id": "run-0007", "task_id": "t-003",
    "agent": "builder", "type": "implement_task",
    "inputs": {"ticket_id": "NP-101",
               "task_spec": {"id": "T2.1", "title": "Add partial refund validation",
                             "acceptance": ["WHEN a refund exceeds the captured amount "
                                            "minus earlier refunds, THE SYSTEM SHALL return 422."]},
               "repo_ref": {"branch": "np-101/refunds", "base": "main"}},
    "constraints": {"max_iterations": 3, "no_new_dependencies": True,
                    "allowed_paths": ["src/", "tests/"]},
    "budget": {"max_tokens": 60000, "max_seconds": 300}}
DOC_RESULT = {
    "contract_version": "0.1", "run_id": "run-0007", "task_id": "t-003", "agent": "builder",
    "status": "succeeded",
    "outputs": {"branch": "np-101/refunds", "commit": COMMIT,
                "summary": "Added partial refund validation and boundary tests.",
                "assumptions": []},
    "artifacts": [{"type": "diff", "uri": "artifacts/run-0007/t-003/patch.diff"},
                  {"type": "check_report", "uri": "artifacts/run-0007/t-003/checks.json"}],
    "metrics": {"iterations": 1, "tokens": 12000, "seconds": 90}, "errors": []}


class ContractTests(unittest.TestCase):
    def test_team2_doc_examples_are_accepted(self):
        self.assertTrue(validate_task(DOC_TASK))
        self.assertTrue(validate_result(DOC_RESULT, DOC_TASK))

    def test_all_four_statuses_are_allowed(self):
        task = new_task()
        for status in ALLOWED_STATUSES:
            make_result(task, status)

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(ContractError):
            make_result(new_task(), "banana")

    def test_unknown_field_is_rejected(self):
        task = new_task()
        task["attempt"] = 1
        with self.assertRaises(ContractError):
            validate_task(task)
        task = new_task()
        task["inputs"]["workdir"] = "/tmp/x"
        with self.assertRaises(ContractError):
            validate_task(task)

    def test_bad_ids_and_types_are_rejected(self):
        for field, value in (("run_id", "run-abc"), ("task_id", "run-1-builder-1"),
                             ("type", "create_plan"), ("agent", "wizard")):
            task = copy.deepcopy(new_task())
            task[field] = value
            with self.assertRaises(ContractError):
                validate_task(task)

    def test_missing_budget_field_is_rejected(self):
        task = new_task()
        del task["budget"]["max_tokens"]
        with self.assertRaises(ContractError):
            validate_task(task)

    def test_budget_seconds_may_be_a_decimal_but_not_zero(self):
        task = new_task()
        task["budget"]["max_seconds"] = 2.5
        self.assertTrue(validate_task(task))
        task["budget"]["max_seconds"] = 0
        with self.assertRaises(ContractError):
            validate_task(task)

    def test_builder_rules_from_the_doc(self):
        for mutate in (lambda t: t["inputs"]["task_spec"].update(acceptance=[]),
                       lambda t: t["inputs"]["task_spec"].update(acceptance=[""]),
                       lambda t: t["inputs"]["repo_ref"].update(branch=""),
                       lambda t: t["constraints"].update(allowed_paths=[]),
                       lambda t: t["constraints"].update(max_iterations=-1),
                       lambda t: t["constraints"].update(no_new_dependencies="yes"),
                       lambda t: t["constraints"].pop("allowed_paths")):
            task = new_task()
            mutate(task)
            with self.assertRaises(ContractError):
                validate_task(task)

    def test_zero_repairs_is_allowed(self):
        task = new_task()
        task["constraints"]["max_iterations"] = 0
        self.assertTrue(validate_task(task))

    def test_repair_context_attempt_must_be_2_or_3(self):
        self.assertTrue(validate_task(new_task(repair={"attempt": 2, "defects": DEFECT})))
        with self.assertRaises(ContractError):
            new_task(repair={"attempt": 4, "defects": DEFECT})

    def test_good_builder_result_is_accepted(self):
        task = new_task()
        self.assertTrue(validate_result(good_builder_result(task), task))

    def test_builder_success_needs_diff_check_report_branch_and_full_commit(self):
        task = new_task()
        for mutate in (lambda r: r.update(artifacts=[]),
                       lambda r: r.update(artifacts=r["artifacts"][:1]),
                       lambda r: r["outputs"].update(commit=None),
                       lambda r: r["outputs"].update(commit="abc123"),
                       lambda r: r["outputs"].update(branch=None)):
            result = good_builder_result(task)
            mutate(result)
            with self.assertRaises(ContractError):
                validate_result(result, task)

    def test_non_succeeded_builder_result_must_explain_itself(self):
        task = new_task()
        for status in ("failed", "needs_clarification", "blocked_by_guardrail"):
            with self.assertRaises(ContractError):
                validate_result(make_result(task, status), task)
            explained = make_result(task, status, errors=[make_error("WHY", "because")])
            self.assertTrue(validate_result(explained, task))

    def test_succeeded_result_must_have_no_errors(self):
        task = new_task()
        result = good_builder_result(task)
        result["errors"] = [make_error("X", "y")]
        with self.assertRaises(ContractError):
            validate_result(result, task)

    def test_errors_must_be_code_and_message_objects(self):
        task = new_task("planner")
        for bad in (["just a string"], [{"code": "X"}], [{"code": "", "message": "m"}]):
            result = make_result(task, "failed")
            result["errors"] = bad
            with self.assertRaises(ContractError):
                validate_result(result, task)

    def test_negative_or_missing_metrics_are_rejected(self):
        task = new_task()
        for mutate in (lambda r: r["metrics"].update(tokens=-1),
                       lambda r: r["metrics"].pop("seconds"),
                       lambda r: r["metrics"].update(iterations=1.5)):
            result = good_builder_result(task)
            mutate(result)
            with self.assertRaises(ContractError):
                validate_result(result, task)

    def test_other_result_problems_are_rejected(self):
        task = new_task()
        for mutate in (lambda r: r.pop("artifacts"),
                       lambda r: r.update(run_id="run-999"),
                       lambda r: r.update(task_id="t-999"),
                       lambda r: r["outputs"].pop("commit"),
                       lambda r: r.update(contract_version="1.0")):
            result = good_builder_result(task)
            mutate(result)
            with self.assertRaises(ContractError):
                validate_result(result, task)

    def test_planner_and_tester_have_their_own_output_shapes(self):
        task = new_task("planner")
        self.assertTrue(validate_result(make_result(task, "succeeded"), task))
        task = new_task("tester")
        self.assertTrue(validate_result(good_tester_result(task), task))

    def test_tester_gets_the_same_strict_input_rules_as_the_builder(self):
        for mutate in (lambda t: t["inputs"]["task_spec"].update(acceptance=[]),
                       lambda t: t["constraints"].update(allowed_paths=[]),
                       lambda t: t["constraints"].pop("max_iterations")):
            task = new_task("tester")
            mutate(task)
            with self.assertRaises(ContractError):
                validate_task(task)

    def test_tester_success_needs_test_report_and_defect_list(self):
        task = new_task("tester")
        result = good_tester_result(task)
        result["artifacts"] = result["artifacts"][:1]
        with self.assertRaises(ContractError):
            validate_result(result, task)

    def test_tester_success_cannot_carry_a_critical_or_high_defect(self):
        task = new_task("tester")
        for severity in ("critical", "high"):
            result = good_tester_result(task)
            result["outputs"]["defects"] = [defect(severity)]
            with self.assertRaises(ContractError):
                validate_result(result, task)
        result = good_tester_result(task)
        result["outputs"]["defects"] = [defect("low")]
        self.assertTrue(validate_result(result, task))

    def test_tester_failed_with_defects_must_start_with_defects_found(self):
        task = new_task("tester")
        wrong = make_result(task, "failed", outputs={"defects": [defect()]},
                            errors=[make_error("budget_exceeded", "x")])
        with self.assertRaises(ContractError):
            validate_result(wrong, task)
        right = make_result(task, "failed", outputs={"defects": [defect()]},
                            errors=[make_error("defects_found", "1 blocking defect: D1")])
        self.assertTrue(validate_result(right, task))

    def test_non_succeeded_tester_result_must_explain_itself(self):
        task = new_task("tester")
        for status in ("failed", "needs_clarification", "blocked_by_guardrail"):
            with self.assertRaises(ContractError):
                validate_result(make_result(task, status), task)

    def test_defect_severity_must_be_a_known_value(self):
        task = new_task("tester")
        result = good_tester_result(task)
        result["outputs"]["defects"] = [defect("catastrophic")]
        with self.assertRaises(ContractError):
            validate_result(result, task)
        with self.assertRaises(ContractError):
            new_task(repair={"attempt": 2, "defects": [defect("catastrophic")]})

    def test_find_artifact_looks_up_by_type(self):
        result = good_builder_result(new_task())
        self.assertEqual(find_artifact(result, "check_report"), "artifacts/run-1/t-1/checks.json")
        self.assertIsNone(find_artifact(result, "log"))


    def test_unsafe_allowed_paths_are_rejected_for_builder_and_tester(self):
        for agent in ("builder", "tester"):
            for bad in ("/etc/passwd", "..", "../outside", "tests/../../x", "C:\\Windows",
                        "\\\\server\\share", "a\x00b"):
                task = new_task(agent)
                task["constraints"]["allowed_paths"] = ["app.py", bad]
                with self.subTest(agent=agent, path=bad):
                    with self.assertRaises(ContractError):
                        validate_task(task)
            task = new_task(agent)
            task["constraints"]["allowed_paths"] = ["app.py", "tests/", "src/northpay/"]
            self.assertTrue(validate_task(task))

    def test_repair_context_is_for_the_builder_only(self):
        repair = {"attempt": 2, "defects": DEFECT}
        self.assertTrue(validate_task(new_task("builder", repair=repair)))
        for agent in ("tester", "planner"):
            with self.subTest(agent=agent):
                with self.assertRaises(ContractError):
                    new_task(agent, repair=repair)

    def test_unknown_tester_artifact_types_are_rejected(self):
        task = new_task("tester")
        result = good_tester_result(task)
        result["artifacts"].append({"type": "screenshot", "uri": "run-1/t-1/x.png"})
        with self.assertRaises(ContractError):
            validate_result(result, task)
        for kind in ("coverage_report", "mutation_report", "static_analysis",
                     "secret_scan", "summary", "generated_tests"):
            result = good_tester_result(task)
            result["artifacts"].append({"type": kind, "uri": f"run-1/t-1/{kind}"})
            self.assertTrue(validate_result(result, task))


if __name__ == "__main__":
    unittest.main()