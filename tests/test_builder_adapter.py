"""The Builder adapter (adapters/builder.py): Team 2's class-shaped Builder -> our manager's function shape."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import orchestrator
import sandbox
from adapters import builder as adapter
from agents import builder as fake_builder
from contract import make_task, validate_result
from tests.test_agents import make_tiny_repo

SPEC = {"id": "NP-101-T1", "title": "x", "acceptance": ["WHEN a THE SYSTEM SHALL b"]}
REF = {"branch": "feature/np-101", "base": "main"}


class Native:  # what Team 2's ResultEnvelope looks like: a dict is enough for the adapter
    pass


class FakeTeam2Agent:
    """Behaves like Team 2's BuilderAgent: writes sandbox_runs/<run>/patch.diff INTO the repo it is given."""
    def __init__(self, repo_path, status="succeeded", patch="from-repo", errors=None, outputs=None, patch_uri=None):
        self.repo_path, self.status, self.errors = repo_path, status, errors or []
        self.patch, self.outputs, self.patch_uri = patch, outputs, patch_uri

    def run(self, task):
        self.seen_task = task
        uri = "sandbox_runs/%s/patch.diff" % task["run_id"]
        artifacts = []
        if self.patch is not None:
            os.makedirs(os.path.join(self.repo_path, "sandbox_runs", task["run_id"]), exist_ok=True)
            text = self.patch
            if text == "from-repo":
                with open(os.path.join(self.repo_path, "app.py"), "a", newline="") as f:
                    f.write("\ndef validate_refund(a, b):\n    return 0 < a <= b\n")
                text = sandbox.git(["diff"], self.repo_path)
                sandbox.git(["checkout", "--", "app.py"], self.repo_path)
            with open(os.path.join(self.repo_path, uri), "w", newline="") as f:
                f.write(text)
            artifacts = [{"type": "patch", "uri": self.patch_uri or uri}]
        return {"contract_version": "0.1", "run_id": task["run_id"], "task_id": task["task_id"],
                "agent": "builder", "status": self.status,
                "outputs": self.outputs or {"branch": task["inputs"]["repo_ref"]["branch"],
                                            "commit": "a" * 40, "summary": "did it", "assumptions": []},
                "artifacts": artifacts, "metrics": {"iterations": 1, "tokens": 7, "seconds": 0.5},
                "errors": self.errors}


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.src = make_tiny_repo()
        self.repo = sandbox.prepare_repo(self.src)
        self.art = tempfile.mkdtemp(prefix="adapter_art_")
        approval = {"gate": "PLAN_APPROVAL", "run_id": "run-1", "approved": True, "approved_by": "t",
                    "approved_at": "2026-01-01T00:00:00+00:00", "why": "t"}
        self.config = orchestrator.make_config(approval, sandbox.head_commit(self.repo), self.art)
        self.task = make_task("run-1", "t-1", "builder", "NP-101", SPEC, REF, orchestrator.CONSTRAINTS,
                              orchestrator.AGENT_BUDGETS["builder"])

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)
        shutil.rmtree(self.art, ignore_errors=True)
        sandbox.destroy_workspace(self.repo)

    def run_with(self, **kwargs):
        make = lambda copy, cmds, approval=None: FakeTeam2Agent(copy, **kwargs)
        result = adapter.BuilderAdapter(make).run(self.task, self.repo, self.config)
        validate_result(result, self.task)  # whatever happens, OUR contract must hold
        return result

    def test_success_becomes_our_standard_result_with_a_diff_and_our_own_check_report(self):
        result = self.run_with()
        self.assertEqual(result["status"], "succeeded")
        kinds = {a["type"] for a in result["artifacts"]}
        self.assertEqual(kinds, {"diff", "check_report"})
        report = json.loads(sandbox.read_artifact(self.art, [a["uri"] for a in result["artifacts"]
                                                             if a["type"] == "check_report"][0]))
        self.assertTrue(all(c["status"] == "passed" for c in report["commands"]))
        self.assertIn("manager rerun", report["source"])
        patch = sandbox.read_artifact(self.art, [a["uri"] for a in result["artifacts"] if a["type"] == "diff"][0])
        self.assertIn("validate_refund", patch)

    def test_their_agent_gets_a_task_spec_with_the_description_their_schema_requires(self):
        seen = []

        def make(copy, cmds, approval=None):
            agent = FakeTeam2Agent(copy)
            seen.append(agent)
            return agent
        adapter.BuilderAdapter(make).run(self.task, self.repo, self.config)
        spec = seen[0].seen_task["inputs"]["task_spec"]
        self.assertTrue(spec["description"].strip())
        self.assertIn(SPEC["title"], spec["description"])
        self.assertNotIn("description", self.task["inputs"]["task_spec"])  # our own task is not changed

    def test_their_agent_is_given_our_approval_in_their_format(self):
        seen = []

        def make(copy, cmds, approval=None):
            seen.append(approval)
            return FakeTeam2Agent(copy)
        adapter.BuilderAdapter(make).run(self.task, self.repo, self.config)
        given = seen[0]["human_plan_approval"]
        self.assertIs(given["approved"], True)
        self.assertEqual(given["approved_ticket_ids"], ["NP-101"])
        self.assertEqual(given["plan_id"], "run-1")
        self.assertTrue(given["approved_by"] and given["approved_at"])

    def test_compiled_python_files_in_their_clone_are_ignored_by_git(self):
        seen = []

        def make(copy, cmds, approval=None):
            os.makedirs(os.path.join(copy, "__pycache__"), exist_ok=True)
            with open(os.path.join(copy, "__pycache__", "app.cpython-314.pyc"), "wb") as f:
                f.write(b"x")
            # what Team 2's sandbox does: make its OWN fresh clone, then ask git what is untracked
            own = tempfile.mkdtemp(prefix="their_clone_")
            self.addCleanup(shutil.rmtree, own, True)
            sandbox.git(["clone", "-q", "--no-hardlinks", copy, os.path.join(own, "r")], own)
            os.makedirs(os.path.join(own, "r", "__pycache__"))
            with open(os.path.join(own, "r", "__pycache__", "app.cpython-314.pyc"), "wb") as f:
                f.write(b"x")
            seen.append(sandbox.git(["ls-files", "--others", "--exclude-standard"], os.path.join(own, "r")).strip())
            return FakeTeam2Agent(copy)
        adapter.BuilderAdapter(make).run(self.task, self.repo, self.config)
        self.assertEqual(seen, [""])  # the .pyc is invisible to git, so their guardrail cannot flag it
        self.assertEqual(sandbox.git(["status", "--porcelain"], self.repo).strip(), "")  # the real repo is untouched

    def test_the_model_is_the_mock_unless_gemini_is_asked_for(self):
        stub = mock.MagicMock()
        stub.MockLLMClient = mock.MagicMock(return_value="mock")
        with mock.patch.dict(sys.modules, {"builder_agent": stub, "builder_agent.llm_client": stub}):
            self.assertEqual(adapter.pick_llm_client({}), "mock")
            with self.assertRaises(adapter.BuilderSetupError):
                adapter.pick_llm_client({"NORTHPAY_BUILDER_LLM": "gemni"})
            stub.GeminiLLMClient = mock.MagicMock(return_value="live")
            self.assertEqual(adapter.pick_llm_client({"NORTHPAY_BUILDER_LLM": "gemini", "GEMINI_API_KEY": "k"}), "live")
            kwargs = stub.GeminiLLMClient.call_args.kwargs
            self.assertEqual(kwargs["api_key"], "k")
            stub.GeminiLLMClient = mock.MagicMock(side_effect=ValueError("Gemini mode requires GEMINI_API_KEY."))
            with self.assertRaises(adapter.BuilderSetupError):
                adapter.pick_llm_client({"NORTHPAY_BUILDER_LLM": "gemini"})

    def test_a_missing_model_setup_is_reported_not_crashed(self):
        def broken(copy, cmds, approval=None):
            raise adapter.BuilderSetupError("Gemini mode requires GEMINI_API_KEY.")
        result = adapter.BuilderAdapter(broken).run(self.task, self.repo, self.config)
        validate_result(result, self.task)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "builder_not_configured")

    def test_the_repo_we_hand_over_is_never_touched(self):
        self.run_with()
        self.assertEqual(sandbox.git(["status", "--porcelain"], self.repo).strip(), "")
        self.assertFalse(os.path.exists(os.path.join(self.repo, "sandbox_runs")))

    def test_their_string_errors_become_code_and_message(self):
        result = self.run_with(status="failed", errors=["CHECK_FAILED: pytest exited 1", "plain text problem"])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0], {"code": "check_failed", "message": "pytest exited 1"})
        self.assertEqual(result["errors"][1]["code"], "builder_failed")

    def test_a_non_succeeded_result_always_explains_itself(self):
        result = self.run_with(status="needs_clarification", patch=None,
                               outputs={"branch": None, "commit": None, "summary": "criteria are vague",
                                        "assumptions": []})
        self.assertEqual(result["errors"][0]["code"], "needs_clarification")
        self.assertIn("vague", result["errors"][0]["message"])

    def test_a_blocked_result_passes_through_as_blocked(self):
        result = self.run_with(status="blocked_by_guardrail", patch=None, errors=["path outside allowed_paths"])
        self.assertEqual(result["status"], "blocked_by_guardrail")

    def test_an_empty_patch_is_not_believed(self):
        result = self.run_with(patch="")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "empty_patch")

    def test_succeeded_without_any_patch_is_not_believed(self):
        result = self.run_with(patch=None)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "no_patch")

    def test_a_patch_that_breaks_the_checks_is_caught_by_our_rerun(self):
        bad = ("diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,2 @@\n"
               " x\n+def broken(:\n")
        result = self.run_with(patch=bad)
        self.assertEqual(result["status"], "failed")

    def test_a_patch_path_that_escapes_their_folder_is_rejected(self):
        result = self.run_with(patch_uri="../../etc/passwd")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"][0]["code"], "builder_bad_result")

    def test_no_recorded_approval_stops_before_anything_runs(self):
        self.config["approval"] = None
        result = adapter.BuilderAdapter(lambda c, m: self.fail("must not be built")).run(
            self.task, self.repo, self.config)
        self.assertEqual(result["status"], "blocked_by_guardrail")
        self.assertEqual(result["errors"][0]["code"], "approval_missing")

    def test_artifacts_dir_inside_the_repo_is_refused(self):
        self.config["artifacts_dir"] = os.path.join(self.repo, "inside")
        result = adapter.BuilderAdapter(lambda c, m: self.fail("must not be built")).run(
            self.task, self.repo, self.config)
        self.assertEqual(result["errors"][0]["code"], "artifacts_dir_invalid")

    def test_a_missing_package_is_a_clear_failed_result_not_a_crash(self):
        def missing(copy, cmds, approval=None):
            raise ImportError("No module named 'builder_agent'")
        result = adapter.BuilderAdapter(missing).run(self.task, self.repo, self.config)
        self.assertEqual(result["errors"][0]["code"], "builder_not_installed")

    def test_cleanup_deletes_only_its_own_folder_not_the_temp_directory(self):
        """Regression: sandbox.destroy_workspace deletes the PARENT folder. The adapter's scratch folder is the
        root itself, so using it would have wiped the whole temp directory."""
        with tempfile.TemporaryDirectory() as private_tmp:
            sentinel = os.path.join(private_tmp, "keep_me.txt")
            open(sentinel, "w").close()
            with mock.patch.object(tempfile, "tempdir", private_tmp):
                self.run_with()
            self.assertTrue(os.path.exists(sentinel), "the adapter deleted something that was not its own")
            self.assertEqual([n for n in os.listdir(private_tmp) if n.startswith("builder_adapter_")], [])


class SwitchTests(unittest.TestCase):
    def pick(self, value=None, modules=None):
        with mock.patch.dict(os.environ), mock.patch.dict(sys.modules, modules or {}):
            os.environ.pop("NORTHPAY_BUILDER", None)
            if value is not None:
                os.environ["NORTHPAY_BUILDER"] = value
            return orchestrator._builder_agent()

    def test_the_stand_in_is_the_default(self):
        self.assertIs(self.pick(), fake_builder.run)
        self.assertIs(self.pick("fake"), fake_builder.run)

    def test_a_typo_is_an_error(self):
        with self.assertRaises(ValueError):
            self.pick("reel")

    def test_real_without_the_package_says_how_to_install_it(self):
        with self.assertRaises(RuntimeError) as caught:
            self.pick("real", {"builder_agent": None, "builder_agent.agent": None})
        self.assertIn("pip install", str(caught.exception))

    def test_real_with_the_package_uses_the_adapter(self):
        fake = mock.MagicMock()
        picked = self.pick("real", {"builder_agent": fake, "builder_agent.agent": fake})
        self.assertEqual(picked.__self__.__class__.__name__, "BuilderAdapter")

    def test_the_registry_in_this_test_run_uses_the_stand_in(self):
        self.assertIs(orchestrator.AGENTS["builder"], fake_builder.run)


if __name__ == "__main__":
    unittest.main()


class CheckScriptTests(unittest.TestCase):
    def test_check_script_reports_pass_and_fail_for_stand_in_agents(self):
        import check_real_builder as check
        src = make_tiny_repo()
        try:
            class Good:
                def __init__(self, copy, cmds, approval=None):
                    self.agent = FakeTeam2Agent(copy)
                    self.llm_client = None

                def run(self, task):
                    return self.agent.run(task)
            stub = mock.MagicMock()
            with mock.patch.dict(sys.modules, {"builder_agent": stub, "builder_agent.llm_client": stub}):
                steps = {s["name"]: s for s in check.run_checks(src, Good)}
            self.assertEqual(steps["B. a valid change comes back succeeded"]["status"], check.PASS)
            self.assertEqual(steps["B. the patch it hands over is not empty"]["status"], check.PASS)

            class Empty(Good):
                def __init__(self, copy, cmds, approval=None):
                    self.agent = FakeTeam2Agent(copy, patch="")
                    self.llm_client = None
            with mock.patch.dict(sys.modules, {"builder_agent": stub, "builder_agent.llm_client": stub}):
                steps = {s["name"]: s for s in check.run_checks(src, Empty)}
            self.assertEqual(steps["B. a valid change comes back succeeded"]["status"], check.FAIL)
        finally:
            shutil.rmtree(src, ignore_errors=True)