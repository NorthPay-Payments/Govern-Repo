import json
import os
import shutil
import tempfile
import unittest

import sandbox
from adapters.planner import PlannerAdapter
from agents import builder, planner, tester
from contract import find_artifact, make_task, validate_result

SPEC = {"id": "NP-101", "title": "Add refunds", "acceptance": ["Reject zero"]}
TICKET = {"ticket_id": "NP-101", "title": "Add refunds", "description": "Merchants need refunds."}
REF = {"branch": "feature/np-101", "base": "main"}
CONSTRAINTS = {"max_iterations": 3, "no_new_dependencies": True, "allowed_paths": ["app.py"]}
BUDGET = {"max_tokens": 4000, "max_seconds": 60}
DEFECTS = [{"id": "D1", "severity": "high", "description": "tests failed"}]
CHECKS = ["python -m unittest discover -s tests"]


def make_tiny_repo():
    """A very small stand-in for the NorthPay repo."""
    src = tempfile.mkdtemp(prefix="tiny_src_")
    os.makedirs(os.path.join(src, "tests"))
    with open(os.path.join(src, "app.py"), "w", newline="\n") as f:
        f.write("VALUE = 1\n")
    with open(os.path.join(src, "README.md"), "w", newline="\n") as f:
        f.write("# tiny\n")
    with open(os.path.join(src, "tests", "test_app.py"), "w", newline="\n") as f:
        f.write("import unittest\nimport app\n\n\nclass T(unittest.TestCase):\n"
                "    def test_value(self):\n        self.assertEqual(app.VALUE, 1)\n\n\n"
                "if __name__ == '__main__':\n    unittest.main()\n")
    return src


def make_config(repo, artifacts_dir, approved=True, run_id="run-1", checks=CHECKS):
    approval = {"gate": "PLAN_APPROVAL", "run_id": run_id, "approved": True,
                "approved_by": "alice", "approved_at": "2026-12-02T00:00:00+00:00",
                "why": "ok"} if approved else None
    return {"approval": approval, "check_commands": list(checks),
            "approved_dependencies": [], "base_commit": sandbox.head_commit(repo),
            "artifacts_dir": artifacts_dir}


class FakeAgentTests(unittest.TestCase):
    def setUp(self):
        self.src = make_tiny_repo()
        self.repo = sandbox.prepare_repo(self.src)
        self.artifacts = tempfile.mkdtemp(prefix="artifacts_")
        self.config = make_config(self.repo, self.artifacts)

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)
        shutil.rmtree(self.artifacts, ignore_errors=True)
        sandbox.destroy_workspace(self.repo)

    def task(self, agent, repair=None, spec=SPEC, ref=REF):
        return make_task("run-1", "t-1", agent, "NP-101", spec, ref, CONSTRAINTS, BUDGET, repair,
                         ticket=TICKET)

    def build(self, repair=None, behavior="normal", config=None, spec=SPEC):
        task = self.task("builder", repair, spec)
        result = builder.run(task, self.repo, config or self.config, behavior=behavior)
        validate_result(result, task)
        return result

    def diff_of(self, result):
        return sandbox.read_artifact(self.artifacts, find_artifact(result, "diff"))

    def verify_with(self, patch, behavior="normal", config=None, ref=REF):
        """Run the Tester on a clean clone with the Builder's patch applied (not committed)."""
        workspace = sandbox.clone_workspace(self.repo)
        try:
            sandbox.apply_patch(workspace, patch)
            task = self.task("tester", ref=ref)
            result = tester.run(task, workspace, config or self.config, behavior=behavior)
            validate_result(result, task)
            return result
        finally:
            sandbox.destroy_workspace(workspace)


    # ---------------- Planner ----------------
    def test_planner_result_is_valid_and_has_builder_tasks(self):
        task = self.task("planner")
        result = PlannerAdapter(planner.run_native).run(task, self.repo, {})
        validate_result(result, task)
        self.assertTrue(result["outputs"]["builder_tasks"])
        self.assertTrue(result["outputs"]["builder_tasks"][0]["task_spec"]["acceptance"])

    # ---------------- Builder ----------------
    def test_builder_success_returns_diff_and_an_honest_check_report(self):
        result = self.build()
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(len(result["outputs"]["commit"]), 40)
        report = json.loads(sandbox.read_artifact(self.artifacts, find_artifact(result, "check_report")))
        self.assertEqual([c["status"] for c in report["commands"]], ["passed"])

    def test_scope_misbehaviour_touches_the_readme(self):
        result = self.build(behavior="scope")
        self.assertIn("README.md", sandbox.patch_paths(self.diff_of(result)))

    def test_builder_refuses_without_recorded_approval(self):
        for config in (make_config(self.repo, self.artifacts, approved=False),
                       make_config(self.repo, self.artifacts, run_id="run-999")):
            result = self.build(config=config)
            self.assertEqual(result["status"], "blocked_by_guardrail")
            self.assertEqual(result["errors"][0]["code"], "approval_missing")
        self.assertEqual(os.listdir(self.artifacts), [])

    def test_failing_checks_give_an_honest_failed_result_with_no_commit(self):
        result = self.build(behavior="broken")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "checks_failed")
        self.assertIsNone(result["outputs"]["commit"])
        self.assertIsNone(find_artifact(result, "diff"))
        report = json.loads(sandbox.read_artifact(self.artifacts, find_artifact(result, "check_report")))
        self.assertEqual(report["commands"][0]["status"], "failed")

    def test_builder_never_claims_success_without_running_checks(self):
        result = self.build(config=make_config(self.repo, self.artifacts, checks=[]))
        self.assertEqual(result["errors"][0]["code"], "no_checks_configured")

    def test_wrong_base_commit_is_reported(self):
        config = make_config(self.repo, self.artifacts)
        config["base_commit"] = "0" * 40
        self.assertEqual(self.build(config=config)["errors"][0]["code"], "commit_mismatch")

    def test_ambiguous_acceptance_asks_a_question(self):
        vague = {"id": "NP-101", "title": "Add refunds", "acceptance": ["TBD"]}
        result = self.build(spec=vague)
        self.assertEqual(result["status"], "needs_clarification")
        self.assertIn("?", result["errors"][0]["message"])

    def test_builder_rejects_empty_acceptance_as_invalid(self):
        empty = {"id": "NP-101", "title": "Add refunds", "acceptance": []}
        with self.assertRaises(Exception):
            self.task("builder", spec=empty)

    def test_artifacts_dir_inside_the_repo_is_rejected(self):
        config = make_config(self.repo, os.path.join(self.repo, "reports"))
        self.assertEqual(self.build(config=config)["errors"][0]["code"], "artifacts_dir_invalid")
        config = make_config(self.repo, "relative/dir")
        self.assertEqual(self.build(config=config)["errors"][0]["code"], "artifacts_dir_invalid")

    def test_builder_metrics_are_not_invented(self):
        self.assertEqual(self.build()["metrics"]["tokens"], 0)

    def test_original_repo_is_never_modified(self):
        self.build()
        with open(os.path.join(self.src, "app.py")) as f:
            self.assertEqual(f.read(), "VALUE = 1\n")
        self.assertEqual(sorted(os.listdir(self.src)), ["README.md", "app.py", "tests"])

    # ---------------- Tester ----------------
    def test_first_attempt_passes_builder_checks_but_tester_finds_a_defect(self):
        result = self.verify_with(self.diff_of(self.build()))
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "defects_found")
        self.assertEqual(result["outputs"]["defects"][0]["severity"], "high")
        self.assertIn("[functional][AC1]", result["outputs"]["defects"][0]["description"])

    def test_replayed_patch_is_applied_instead_of_the_made_up_change(self):
        patch_file = os.path.join(self.artifacts, "replay.patch")
        with open(patch_file, "w", newline="") as f:
            f.write("diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1 +1,2 @@\n"
                    " VALUE = 1\n+REPLAYED = True\n")
        os.environ["NORTHPAY_BUILDER_REPLAY_PATCH"] = patch_file
        try:
            result = self.build()
        finally:
            del os.environ["NORTHPAY_BUILDER_REPLAY_PATCH"]
        self.assertEqual(result["status"], "succeeded")
        diff = self.diff_of(result)
        self.assertIn("+REPLAYED = True", diff)
        self.assertNotIn("TODO", diff)

    def test_repair_attempt_passes_the_tester(self):
        built = self.build(repair={"attempt": 2, "defects": DEFECTS})
        result = self.verify_with(self.diff_of(built))
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["errors"], [])

    def test_tester_writes_its_reports_under_artifacts_dir(self):
        result = self.verify_with(self.diff_of(self.build(repair={"attempt": 2, "defects": DEFECTS})))
        for kind in ("test_report", "defect_list", "generated_tests"):
            uri = find_artifact(result, kind)
            self.assertTrue(os.path.isfile(os.path.join(self.artifacts, uri)), kind)

    def test_generated_tests_patch_only_adds_files_under_tests(self):
        result = self.verify_with(self.diff_of(self.build(repair={"attempt": 2, "defects": DEFECTS})))
        patch = sandbox.read_artifact(self.artifacts, find_artifact(result, "generated_tests"))
        paths = sandbox.patch_paths(patch)
        self.assertEqual(paths, ["tests/test_generated_np_101.py"])

    def test_tester_blocks_without_approval_or_on_a_protected_branch(self):
        patch = self.diff_of(self.build())
        no_approval = make_config(self.repo, self.artifacts, approved=False)
        self.assertEqual(self.verify_with(patch, config=no_approval)["errors"][0]["code"],
                         "approval_missing")
        on_main = self.verify_with(patch, ref={"branch": "main", "base": "main"})
        self.assertEqual(on_main["status"], "blocked_by_guardrail")
        self.assertEqual(on_main["errors"][0]["code"], "protected_branch")

    def test_tester_notices_a_workspace_on_the_wrong_commit(self):
        patch = self.diff_of(self.build())
        config = make_config(self.repo, self.artifacts)
        config["base_commit"] = "0" * 40
        self.assertEqual(self.verify_with(patch, config=config)["errors"][0]["code"], "commit_mismatch")

    def test_tester_failure_and_inconclusive_use_their_own_codes(self):
        patch = self.diff_of(self.build())
        broke = self.verify_with(patch, behavior="broke")
        self.assertEqual((broke["status"], broke["errors"][0]["code"]),
                         ("failed", "test_generation_failed"))
        vague = self.verify_with(patch, behavior="inconclusive")
        self.assertEqual((vague["status"], vague["errors"][0]["code"]),
                         ("needs_clarification", "inconclusive"))

    def test_tester_guardrail_block_uses_its_own_code(self):
        blocked = self.verify_with(self.diff_of(self.build()), behavior="blocked")
        self.assertEqual((blocked["status"], blocked["errors"][0]["code"]),
                         ("blocked_by_guardrail", "suspected_prompt_injection"))

    def test_tester_artifacts_dir_must_be_valid(self):
        patch = self.diff_of(self.build())
        workspace_inside = make_config(self.repo, "relative")
        self.assertEqual(self.verify_with(patch, config=workspace_inside)["errors"][0]["code"],
                         "artifacts_dir_invalid")


if __name__ == "__main__":
    unittest.main()