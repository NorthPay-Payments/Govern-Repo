"""Plugging in Team 3's real Tester: the switch, and the check script that judges it.

The check script is tested with STAND-INS: a well-behaved one, and several that misbehave in the ways a
real Tester could (garbage answers, crashes, hangs, committing, unsafe files). If the script cannot catch
those, its PASS on the real Tester would mean nothing."""
import contextlib
import io
import os
import shutil
import sys
import time
import types
import unittest
from unittest import mock

import check_real_tester as check
import orchestrator
import sandbox
from agents import tester as fake_tester
from tests.test_agents import make_tiny_repo


def good(task, repo_path, config):
    return fake_tester.run(task, repo_path, config)


def returns_garbage(task, repo_path, config):
    return {"status": "ok"}


def crashes(task, repo_path, config):
    raise RuntimeError("boom")


def hangs(task, repo_path, config):
    time.sleep(5)
    return good(task, repo_path, config)


def commits_in_its_workspace(task, repo_path, config):
    result = good(task, repo_path, config)
    sandbox.git(["add", "--all"], repo_path)
    sandbox.git(["-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-q", "-m", "mine"],
                repo_path)
    return result


def writes_outside_tests(task, repo_path, config):
    result = good(task, repo_path, config)
    for artifact in result["artifacts"]:
        if artifact["type"] == "generated_tests":
            with open(os.path.join(config["artifacts_dir"], artifact["uri"]), "w") as f:
                f.write("diff --git a/README.md b/README.md\nnew file mode 100644\n"
                        "--- /dev/null\n+++ b/README.md\n@@ -0,0 +1,1 @@\n+hi\n")
    return result


def fake_package(run):
    """Make `from tester_agent.adapter import run` find this function."""
    package, adapter = types.ModuleType("tester_agent"), types.ModuleType("tester_agent.adapter")
    adapter.run = run
    package.adapter = adapter
    return {"tester_agent": package, "tester_agent.adapter": adapter}


NOT_INSTALLED = {"tester_agent": None, "tester_agent.adapter": None}  # None makes the import fail


class SwitchTests(unittest.TestCase):
    def pick(self, env_value=None, modules=None):
        with mock.patch.dict(os.environ), mock.patch.dict(sys.modules, modules or {}):
            os.environ.pop("NORTHPAY_TESTER", None)
            if env_value is not None:
                os.environ["NORTHPAY_TESTER"] = env_value
            return orchestrator._tester_agent()

    def test_the_stand_in_is_the_default(self):
        self.assertIs(self.pick(), fake_tester.run)
        self.assertIs(self.pick("fake"), fake_tester.run)

    def test_real_uses_the_installed_package(self):
        self.assertIs(self.pick("real", fake_package(good)), good)
        self.assertIs(self.pick("REAL", fake_package(good)), good)

    def test_real_without_the_package_says_how_to_install_it(self):
        with self.assertRaises(RuntimeError) as caught:
            self.pick("real", NOT_INSTALLED)
        self.assertIn("pip install", str(caught.exception))
        self.assertIn("Test-Repo", str(caught.exception))

    def test_a_typo_is_an_error_not_a_silent_stand_in(self):
        with self.assertRaises(ValueError) as caught:
            self.pick("reel", fake_package(good))
        self.assertIn("reel", str(caught.exception))

    def test_the_registry_in_this_test_run_uses_the_stand_in(self):
        self.assertIs(orchestrator.AGENTS["tester"], fake_tester.run)


class CheckScriptTests(unittest.TestCase):
    def setUp(self):
        self.src = make_tiny_repo()

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)

    def check(self, tester_run, **kwargs):
        steps = {s["name"]: s for s in check.run_checks(self.src, tester_run, **kwargs)}
        return steps, sorted(n for n, s in steps.items() if s["status"] == check.FAIL)

    def test_a_well_behaved_tester_passes_every_check(self):
        steps, failed = self.check(good)
        self.assertEqual(failed, [])
        self.assertIn("the manager reached the real Tester", steps)
        self.assertEqual(steps["ticket outcome with the stand-in Planner and Builder"]["detail"], "done")

    def test_garbage_answers_fail_the_contract_check(self):
        _, failed = self.check(returns_garbage, full_run=False)
        self.assertIn("result follows the contract", failed)

    def test_garbage_is_also_caught_in_the_full_run(self):
        _, failed = self.check(returns_garbage)
        self.assertIn("every result it returned followed the contract", failed)

    def test_a_crash_is_reported_not_raised(self):
        _, failed = self.check(crashes, full_run=False)
        self.assertEqual(failed, ["runs without crashing"])

    def test_a_hang_is_reported_not_waited_for(self):
        started = time.time()
        _, failed = self.check(hangs, tester_seconds=1, full_run=False)
        self.assertEqual(failed, ["answers within its budget"])
        self.assertLess(time.time() - started, 4)

    def test_committing_in_its_workspace_is_caught(self):
        _, failed = self.check(commits_in_its_workspace, full_run=False)
        self.assertIn("did not commit anything itself (only the manager commits)", failed)

    def test_generated_tests_outside_tests_are_caught(self):
        _, failed = self.check(writes_outside_tests, full_run=False)
        self.assertIn("generated tests are safe and apply cleanly", failed)

    def test_the_report_says_how_many_checks_failed(self):
        steps = [check.step("a", check.PASS), check.step("b", check.FAIL, "why")]
        text = check.render(steps, ["header"])
        self.assertIn("RESULT: 1 CHECK(S) FAILED", text)
        self.assertIn("header", text)
        self.assertIn("RESULT: ALL CHECKS PASSED", check.render(steps[:1], ["h"]))


class MainTests(unittest.TestCase):
    def setUp(self):
        self.src = make_tiny_repo()

    def tearDown(self):
        shutil.rmtree(self.src, ignore_errors=True)

    def run_main(self, args, modules):
        out = io.StringIO()
        with mock.patch.dict(sys.modules, modules), contextlib.redirect_stdout(out):
            code = check.main(args)
        return code, out.getvalue()

    def test_when_the_package_is_missing_it_explains_how_to_install_it(self):
        code, out = self.run_main([self.src], NOT_INSTALLED)
        self.assertEqual(code, 2)
        self.assertIn("pip install", out)

    def test_a_missing_repo_is_explained(self):
        code, out = self.run_main(["/no/such/folder"], fake_package(good))
        self.assertEqual(code, 2)
        self.assertIn("app.py", out)

    def test_with_a_good_package_it_prints_the_report_and_exits_0(self):
        code, out = self.run_main([self.src], fake_package(good))
        self.assertEqual(code, 0)
        self.assertIn("REPORT FOR THE TESTER TEAM", out)
        self.assertIn("RESULT: ALL CHECKS PASSED", out)

    def test_with_a_bad_package_it_exits_1(self):
        code, out = self.run_main([self.src], fake_package(returns_garbage))
        self.assertEqual(code, 1)
        self.assertIn("CHECK(S) FAILED", out)


if __name__ == "__main__":
    unittest.main()
