"""PLANNER ADAPTER (manager side). Translates between OUR standard envelope and Team 1's NATIVE v0.1 envelope.
"""
import json
import os
import shlex
import sys
import subprocess
import tempfile

import sandbox
from contract import ALLOWED_STATUSES, ContractError, make_error, make_result, validate_task

NATIVE_VERSION = "0.1"
# What the Planner may READ. Reading is not writing: our allowed_paths policy is for the Builder and Tester.
READ_PATHS = ["app.py", "tests/", "README.md"]


def to_native_task(task, repo_path, config):
    inputs, constraints, budget = task["inputs"], task["constraints"], task["budget"]
    native_inputs = {"ticket": dict(inputs["ticket"]),
                     # Team 1 reads a LOCAL checkout (read-only); our "branch" is the work branch, so send the base.
                     "repo_ref": {"path": repo_path, "branch": inputs["repo_ref"]["base"]}}
    if inputs.get("clarifications"):
        native_inputs["clarifications"] = list(inputs["clarifications"])
    native_constraints = {"max_iterations": min(max(constraints["max_iterations"], 1), 5),
                          "read_paths": list(READ_PATHS)}
    if config.get("approved_dependencies") is not None:
        native_constraints["approved_dependencies"] = list(config["approved_dependencies"])
    return {"contract_version": NATIVE_VERSION, "run_id": task["run_id"], "task_id": task["task_id"],
            "agent": "planner", "type": "plan_ticket", "inputs": native_inputs,
            "constraints": native_constraints,
            "budget": {"max_tokens": budget["max_tokens"], "max_seconds": budget["max_seconds"]}}


def _error(item):
    if isinstance(item, dict):
        code, message = str(item.get("code") or "error"), str(item.get("message") or "")
    else:  # an old "CODE: message" string
        code, _, message = str(item).partition(": ")
    return make_error(code.lower(), message or code)  # our codes are lowercase snake_case


def from_native_result(native, task):
    if not isinstance(native, dict):
        raise ContractError("the Planner's answer is not a JSON object")
    for key in ("run_id", "task_id", "status"):
        if key not in native:
            raise ContractError(f"the Planner's answer is missing '{key}'")
    if native["run_id"] != task["run_id"] or native["task_id"] != task["task_id"]:
        raise ContractError("the Planner's answer belongs to a different run or task")
    status = native["status"]
    if status not in ALLOWED_STATUSES:
        raise ContractError(f"the Planner returned an unknown status '{status}'")
    try:
        out = native.get("outputs") or {}
        questions = [str(q) for q in out.get("open_questions") or []]
        errors = [_error(e) for e in native.get("errors") or []]
        if status != "succeeded" and not errors:  # needs_clarification and blocked results have none
            detail = "; ".join(questions)
            if out.get("escalate_to_human"):
                detail = detail or "the Planner's guardrail stopped this ticket and asks for a human"
            errors = [make_error(status, detail or "no details given")]
        m = native.get("metrics") or {}
        metrics = {"iterations": int(m.get("iterations", 0)), "tokens": int(m.get("tokens", 0)),
                   "seconds": float(m.get("seconds", 0))}
        if "llm_calls" in m:
            metrics["llm_calls"] = int(m["llm_calls"])
        artifacts = [{"type": str(a["type"]), "uri": str(a["uri"])} for a in native.get("artifacts") or []]
        outputs = {"plan": out.get("plan") or {}, "builder_tasks": list(out.get("builder_tasks") or []),
                   "open_questions": questions}
    except (TypeError, ValueError, KeyError, AttributeError) as e:
        raise ContractError(f"the Planner's answer could not be read: {e}") from e
    return make_result(task, status, outputs, errors, artifacts, metrics)


class PlannerAdapter:
    def __init__(self, call_native):
        self.call_native = call_native

    def run(self, task, repo_path, config, behavior=None):
        validate_task(task)
        config = config or {}
        raw = self.call_native(to_native_task(task, repo_path, config), behavior=behavior or "normal",
                               artifacts_dir=config.get("artifacts_dir"))
        result = from_native_result(raw, task)
        if config.get("artifacts_dir"):  # keep EVERYTHING they sent, even what our result has no field for
            uri = sandbox.write_artifact(config["artifacts_dir"], task["run_id"], task["task_id"],
                                         "planner_native_result.json", json.dumps(raw, indent=2))
            result["artifacts"].append({"type": "native_result", "uri": uri})
        return result


def cli_transport(command, llm="mock", timeout=300):
    """Run Team 1's real Planner as a separate program: `<command> --llm X [--artifacts D] run <file> --format json`.
    UNTESTED against the real program (its packages are not installed where this was written):
    try it with NORTHPAY_PLANNER_COMMAND set, as described in the README."""
    def call(native_task, behavior=None, artifacts_dir=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "task.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(native_task, f)
            parts = shlex.split(command)
            if parts and parts[0] == "python":
                parts[0] = sys.executable  # the Python running us (your venv), not whichever 'python' Windows finds first
            argv = [*parts, "--llm", llm]
            if artifacts_dir:
                argv += ["--artifacts", artifacts_dir]
            argv += ["run", path, "--format", "json"]
            proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        try:  # a failed result still comes back as JSON (exit code 1), so read stdout either way
            return json.loads(proc.stdout)
        except ValueError as e:
            raise ContractError(f"the Planner printed no JSON (exit {proc.returncode}): "
                                f"{proc.stderr.strip()[-300:]}") from e
    return call