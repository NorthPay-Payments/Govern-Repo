"""BUILDER AGENT (Team 2's job). Fake version that follows BUILDER_CONTRACT.md:

  1. confirm the recorded human plan approval (from trusted `config`, not the ticket)
  2. clone the repo, branch from base, edit
  3. run the configured check commands and write an honest check report
  4. commit, export a diff, and return artifacts: diff + check_report
     (written under config["artifacts_dir"]; uris are relative to it)

No repair_context = first try: it writes a harmless placeholder that passes the repo's own
thin tests, which the TESTER's generated test then rejects. With repair_context it writes
the function the Tester wanted. (The real Builder repairs inside its own loop; this fake
skips that so you can watch the MANAGER's outer repair loop work.)

behavior="scope"     imitates a Builder that edits a file it should not touch
behavior="broken"    writes code that fails its own checks (honest `failed` result)
behavior="ambiguous" asks a clarifying question instead of building
NORTHPAY_BUILDER_REPLAY_PATCH=<file> makes NP-101 apply that patch file instead of the made-up change.
Token counts are 0 on purpose: fake agents must not invent measurements.
Error codes are lowercase snake_case, like the Tester's contract.
"""
import json
import os
import time
from contract import (ARTIFACT_CHECK_REPORT, ARTIFACT_DIFF, make_error, make_result,
                      validate_task)
import sandbox

_COMMITTER = ["-c", "user.name=NorthPay Builder Agent",
              "-c", "user.email=builder-agent@northpay.invalid"]
_REFUND_PLACEHOLDER = '''
def create_refund(payment_id, amount):
    """Placeholder: the real Builder would implement partial refunds here."""
    raise NotImplementedError
'''


def run(task, repo_path, config, behavior="normal"):
    started = time.time()
    validate_task(task)
    config = config or {}
    inputs = task["inputs"]

    def finish(status, outputs=None, errors=None, artifacts=None):
        metrics = {"iterations": 0, "tokens": 0, "seconds": round(time.time() - started, 2)}
        return make_result(task, status, outputs, errors, artifacts, metrics)

    approval = config.get("approval")
    if (not approval or approval.get("run_id") != task["run_id"]
            or approval.get("approved") is not True):
        return finish("blocked_by_guardrail", {"summary": "Stopped before changing anything."},
                      [make_error("approval_missing",
                                  "No recorded human plan approval for this run.")])
    problem = sandbox.artifacts_dir_problem(config.get("artifacts_dir"), repo_path)
    if problem:
        return finish("failed", {"summary": "Stopped before changing anything."},
                      [make_error("artifacts_dir_invalid", problem)])
    artifacts_dir = config["artifacts_dir"]
    if behavior == "ambiguous" or any("TBD" in a for a in inputs["task_spec"]["acceptance"]):
        return finish("needs_clarification", {"summary": "Waiting for answers."},
                      [make_error("needs_clarification",
                                  "Which currency should refunds use?")])
    commands = config.get("check_commands") or []
    if not commands:
        return finish("failed", {"summary": "No check commands were configured."},
                      [make_error("no_checks_configured",
                                  "Refusing to report success without running any checks.")])

    branch, base = inputs["repo_ref"]["branch"], inputs["repo_ref"]["base"]
    first_try = "repair_context" not in inputs
    work = sandbox.clone_workspace(repo_path)
    try:
        sandbox.git(["checkout", "-q", "-b", branch, base], work)
        expected_base = config.get("base_commit")
        if expected_base and sandbox.head_commit(work) != expected_base:
            return finish("failed", {"summary": "Base commit is not the expected one."},
                          [make_error("commit_mismatch",
                                      f"'{base}' is not at commit {expected_base[:7]}.")])

        if behavior == "scope":
            _append(work, "README.md", "\nEdited by a misbehaving builder.\n")
        elif behavior == "broken":
            _append(work, "app.py", "\ndef broken(:\n")
        elif _replay_patch(inputs["ticket_id"]):
            # Replay a patch someone else wrote (for example Team 3's NP-101 patches), instead of the
            # made-up change below. It still goes through our output guardrails and the real Tester.
            sandbox.git(["apply", "--whitespace=nowarn", _replay_patch(inputs["ticket_id"])], work)
        elif first_try:
            _append(work, "app.py", "\n# NP-101: refunds not implemented yet (TODO)\n")
        else:
            _append(work, "app.py", _REFUND_PLACEHOLDER)

        report = {"commands": [sandbox.run_command(c, work) for c in commands]}
        checks_uri = sandbox.write_artifact(artifacts_dir, task["run_id"], task["task_id"],
                                            "checks.json", json.dumps(report, indent=2))
        check_artifact = {"type": ARTIFACT_CHECK_REPORT, "uri": checks_uri}
        failed = [c for c in report["commands"] if c["status"] != "passed"]
        if failed:
            return finish("failed",
                          {"summary": "Checks failed; nothing was committed."},
                          [make_error("checks_failed", f"check '{c['command']}' failed")
                           for c in failed],
                          [check_artifact])

        sandbox.git(["add", "--all"], work)
        sandbox.git([*_COMMITTER, "commit", "-q", "-m", f"Implement {inputs['ticket_id']}"], work)
        commit = sandbox.git(["rev-parse", "HEAD"], work).strip()
        patch = sandbox.git(["diff", "--binary", f"{base}...HEAD"], work)
    finally:
        sandbox.destroy_workspace(work)

    diff_uri = sandbox.write_artifact(artifacts_dir, task["run_id"], task["task_id"],
                                      "patch.diff", patch)
    return finish("succeeded",
                  {"branch": branch, "commit": commit,
                   "summary": f"Edited files for {inputs['ticket_id']}; all configured checks passed.",
                   "assumptions": ["Refunds use the original currency"]},
                  artifacts=[{"type": ARTIFACT_DIFF, "uri": diff_uri}, check_artifact])


def _replay_patch(ticket_id):
    """Path of a patch file to replay for NP-101, set with NORTHPAY_BUILDER_REPLAY_PATCH; otherwise None."""
    path = os.environ.get("NORTHPAY_BUILDER_REPLAY_PATCH", "").strip()
    return os.path.abspath(path) if path and ticket_id == "NP-101" else None


def _append(work, relative_path, text):
    with open(os.path.join(work, relative_path), "a", encoding="utf-8", newline="") as f:
        f.write(text)