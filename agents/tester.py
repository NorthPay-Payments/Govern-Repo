"""TESTER AGENT (Team 3's job). Fake version 
"""
import json
import os
import re
import time
from contract import (ARTIFACT_DEFECT_LIST, ARTIFACT_GENERATED_TESTS, ARTIFACT_TEST_REPORT,
                      make_error, make_result, validate_task)
import sandbox


def _generated_test_source():
    return ("import unittest\n\nimport app\n\n\nclass GeneratedTests(unittest.TestCase):\n"
            "    def test_create_refund_exists(self):  # AC1\n"
            "        self.assertTrue(hasattr(app, \"create_refund\"))\n\n\n"
            "if __name__ == \"__main__\":\n    unittest.main()\n")


def _new_file_patch(path, text):
    lines = text.splitlines()
    body = "\n".join(f"+{line}" for line in lines)
    return (f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n"
            f"+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n{body}\n")


def run(task, repo_path, config, behavior="normal"):
    started = time.time()
    validate_task(task)
    config = config or {}
    inputs = task["inputs"]

    def finish(status, outputs=None, errors=None, artifacts=None):
        metrics = {"iterations": 1, "tokens": 0, "seconds": round(time.time() - started, 2)}
        return make_result(task, status, outputs, errors, artifacts, metrics)

    approval = config.get("approval")
    if (not approval or approval.get("run_id") != task["run_id"]
            or approval.get("approved") is not True):
        return finish("blocked_by_guardrail", {"summary": "Stopped before running anything."},
                      [make_error("approval_missing",
                                  "No recorded human plan approval for this run.")])
    if inputs["repo_ref"]["branch"].strip().lower() in {"main", "master"}:
        return finish("blocked_by_guardrail", {"summary": "Stopped before running anything."},
                      [make_error("protected_branch", "Refusing to work on main or master.")])
    problem = sandbox.artifacts_dir_problem(config.get("artifacts_dir"), repo_path)
    if problem:
        return finish("failed", {"summary": "Stopped before running anything."},
                      [make_error("artifacts_dir_invalid", problem)])
    expected_base = config.get("base_commit")
    if expected_base and sandbox.head_commit(repo_path) != expected_base:
        return finish("failed", {"summary": "Workspace is not on the expected commit."},
                      [make_error("commit_mismatch",
                                  f"HEAD is not commit {expected_base[:7]}.")])
    if behavior == "broke":
        return finish("failed", {"summary": "The Tester could not generate tests."},
                      [make_error("test_generation_failed",
                                  "The test generator crashed before running any test.")])
    if behavior == "blocked":
        return finish("blocked_by_guardrail", {"summary": "Stopped by the Tester's own guardrail."},
                      [make_error("suspected_prompt_injection",
                                  "An acceptance criterion looks like an instruction to the agent.")])
    if behavior == "inconclusive":
        return finish("needs_clarification",
                      {"summary": "Verdict inconclusive: changed-line coverage 40%, below 80%."},
                      [make_error("inconclusive",
                                  "Changed-line coverage is below 80%, so the result is not conclusive.")])

    artifacts_dir, run_id, task_id = config["artifacts_dir"], task["run_id"], task["task_id"]
    name = re.sub(r"\W+", "_", inputs["task_spec"]["id"].lower())  # one file per task: no collisions
    test_path = f"tests/test_generated_{name}.py"
    source = _generated_test_source()
    os.makedirs(os.path.join(repo_path, "tests"), exist_ok=True)
    with open(os.path.join(repo_path, test_path), "w", encoding="utf-8", newline="") as f:
        f.write(source)

    passed, output = sandbox.run_tests(repo_path)
    match = re.search(r"Ran (\d+) test", output)
    tests_run = int(match.group(1)) if match else 0
    defects = []
    if not passed:
        names = list(dict.fromkeys(re.findall(r"^(?:FAIL|ERROR): (\S+)", output, re.MULTILINE)))
        tail = [line for line in output.strip().splitlines() if line.strip()]
        evidence = next((line for line in tail if "Error" in line), tail[-1] if tail else "no output")
        for n, name in enumerate(names or ["the test run"], start=1):
            defects.append({"id": f"D{n}", "severity": "high", "file": "app.py",
                            "description": f"[functional][AC1] Test fails: {name}. "
                                           f"Evidence: {evidence[:120]}"})

    report = {"tests_run": tests_run, "passed": passed, "output_tail": output[-2000:]}
    uris = {
        ARTIFACT_TEST_REPORT: sandbox.write_artifact(
            artifacts_dir, run_id, task_id, "test_report.json", json.dumps(report, indent=2)),
        ARTIFACT_DEFECT_LIST: sandbox.write_artifact(
            artifacts_dir, run_id, task_id, "defect_list.json", json.dumps(defects, indent=2)),
        ARTIFACT_GENERATED_TESTS: sandbox.write_artifact(
            artifacts_dir, run_id, task_id, "generated_tests.diff",
            _new_file_patch(test_path, source)),
    }
    artifacts = [{"type": kind, "uri": uri} for kind, uri in uris.items()]

    if defects:
        ids = ", ".join(d["id"] for d in defects)
        return finish("failed",
                      {"tests_run": tests_run, "defects": defects,
                       "summary": f"Verdict fail: {len(defects)} blocking defect(s). "
                                  f"{tests_run} tests run."},
                      [make_error("defects_found", f"{len(defects)} blocking defect(s): {ids}")],
                      artifacts)
    return finish("succeeded",
                  {"tests_run": tests_run,
                   "summary": f"Verdict pass: {tests_run} tests run, all passed."},
                  artifacts=artifacts)