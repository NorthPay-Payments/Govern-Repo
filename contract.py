"""
THE CONTRACT: the shared message format.

Shape follows Team 2's schemas and BUILDER_CONTRACT.md (Contract v0.1) and the
assignment's Appendix B. Like theirs, it is STRICT: unknown fields are rejected,
so a typo or an extra field fails loudly instead of being silently ignored.

Errors are objects {code, message} (Team 1 and Team 2's doc agree on this).
FREEZE (see docs/contract-freeze.md): each agent has its OWN version in CONTRACT_VERSIONS, so the
Tester can freeze at "1.0" while the Planner and Builder stay at "0.1". The parts marked
"TESTER CONTRACT" below are covered by tests/frozen/tester_contract.json: after the freeze,
changing them needs an RFC and an ADR on both sides (Team 3 and Team 4).

NOTE: `repair_context` (the Tester's defects sent back to the Builder) is OUR
optional field. Team 2's BUILDER_CONTRACT.md does not list it yet: ask them to add it.
"""
import copy
import re

# One version per agent. A result always echoes the version of the task it answers.
# Freeze day for the Tester: change "tester" to "1.0" HERE and in the Tester's supported versions
# on the same day, then regenerate the frozen snapshot (docs/contract-freeze.md).
CONTRACT_VERSIONS = {"planner": "0.1", "builder": "0.1", "tester": "0.1"}
ALLOWED_STATUSES = {"succeeded", "failed", "needs_clarification", "blocked_by_guardrail"}
AGENT_TYPES = {"planner": "create_plan", "builder": "implement_task", "tester": "verify_change"}

ARTIFACT_DIFF = "diff"
ARTIFACT_CHECK_REPORT = "check_report"
# --- TESTER CONTRACT (frozen at v1.0; TESTER_CONTRACT.md sections 3 and 5) -----------------
ARTIFACT_TEST_REPORT = "test_report"
ARTIFACT_DEFECT_LIST = "defect_list"
ARTIFACT_GENERATED_TESTS = "generated_tests"
TESTER_ARTIFACT_KINDS = {ARTIFACT_TEST_REPORT, ARTIFACT_DEFECT_LIST, ARTIFACT_GENERATED_TESTS,
                         "coverage_report", "mutation_report", "static_analysis",
                         "secret_scan", "summary"}
# The defect shape is SHARED with the Builder's repair_context: a change needs Team 2 in the RFC too.
SEVERITIES = {"critical", "high", "medium", "low"}
DEFECT_KEYS = {"id", "severity", "description"}
# --- end TESTER CONTRACT ---------------------------------------------------------------------

TASK_KEYS = {"contract_version", "run_id", "task_id", "agent", "type",
             "inputs", "constraints", "budget"}
INPUT_REQUIRED = {"ticket_id", "task_spec", "repo_ref"}
INPUT_ALLOWED = INPUT_REQUIRED | {"repair_context"}
# The Planner works from a full ticket, not a task_spec (it PRODUCES task_specs).
PLANNER_INPUT_REQUIRED = {"ticket_id", "ticket", "repo_ref"}
PLANNER_INPUT_ALLOWED = PLANNER_INPUT_REQUIRED | {"clarifications"}
TICKET_REQUIRED = {"ticket_id", "title"}
TICKET_ALLOWED = TICKET_REQUIRED | {"description", "source"}
CONSTRAINT_KEYS = {"max_iterations", "no_new_dependencies", "allowed_paths"}
RESULT_KEYS = {"contract_version", "run_id", "task_id", "agent", "status",
               "outputs", "artifacts", "metrics", "errors"}
METRIC_KEYS = {"iterations", "tokens", "seconds"}
PLANNER_METRIC_EXTRA = {"llm_calls"}  # optional, Planner only (the Tester's metrics stay exactly three)
BUDGET_KEYS = {"max_tokens", "max_seconds"}
COMMIT_ID = re.compile(r"[0-9a-f]{40}")

# Each agent has its own output shape (Team 2's schema only describes the Builder's).
OUTPUT_DEFAULTS = {
    "planner": {"plan": {}, "builder_tasks": [], "open_questions": []},
    "builder": {"branch": None, "commit": None, "summary": "", "assumptions": []},
    "tester": {"tests_run": 0, "defects": [], "summary": ""},
}


class ContractError(Exception):
    """Raised when an envelope does not follow the contract."""


def _require(condition, message):
    if not condition:
        raise ContractError(message)


def _keys(obj, name, required, allowed=None):
    allowed = required if allowed is None else allowed
    _require(isinstance(obj, dict), f"{name} must be an object")
    missing, extra = required - set(obj), set(obj) - allowed
    _require(not missing, f"{name} is missing {sorted(missing)}")
    _require(not extra, f"{name} has unknown fields {sorted(extra)}")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _non_empty_str(value):
    return isinstance(value, str) and value.strip() != ""


def make_error(code, message):
    return {"code": code, "message": message}


def make_task(run_id, task_id, agent, ticket_id, task_spec, repo_ref,
              constraints, budget, repair_context=None, ticket=None, clarifications=None):
    if agent == "planner":  # the Planner reads a full ticket; the others read a task_spec
        inputs = {"ticket_id": ticket_id,
                  "ticket": copy.deepcopy(ticket),
                  "repo_ref": copy.deepcopy(repo_ref)}
        if clarifications:
            inputs["clarifications"] = list(clarifications)
    else:
        inputs = {"ticket_id": ticket_id,
                  "task_spec": copy.deepcopy(task_spec),
                  "repo_ref": copy.deepcopy(repo_ref)}
    if repair_context is not None:  # validate_task rejects it for every agent except the Builder
        inputs["repair_context"] = copy.deepcopy(repair_context)
    task = {
        "contract_version": CONTRACT_VERSIONS[agent],
        "run_id": run_id,
        "task_id": task_id,
        "agent": agent,
        "type": AGENT_TYPES[agent],
        "inputs": inputs,
        "constraints": copy.deepcopy(constraints),
        "budget": copy.deepcopy(budget),
    }
    validate_task(task)
    return task


def make_result(task, status, outputs=None, errors=None, artifacts=None, metrics=None):
    _require(status in ALLOWED_STATUSES, f"Invalid status: {status}")
    return {
        "contract_version": task["contract_version"],  # echo the version we were asked in
        "run_id": task["run_id"],
        "task_id": task["task_id"],
        "agent": task["agent"],
        "status": status,
        "outputs": {**copy.deepcopy(OUTPUT_DEFAULTS[task["agent"]]), **(outputs or {})},
        "artifacts": artifacts or [],
        "metrics": {"iterations": 0, "tokens": 0, "seconds": 0, **(metrics or {})},
        "errors": errors or [],
    }


def find_artifact(result, artifact_type):
    """Return the uri of the first artifact of this type, or None."""
    for artifact in result.get("artifacts", []):
        if artifact.get("type") == artifact_type:
            return artifact["uri"]
    return None


def validate_task(task):
    """Agents use this to reject bad input."""
    _keys(task, "task", TASK_KEYS)
    _require(isinstance(task["run_id"], str) and re.fullmatch(r"run-[0-9]+", task["run_id"]),
             "run_id must look like run-7")
    _require(isinstance(task["task_id"], str) and re.fullmatch(r"t-[0-9]+", task["task_id"]),
             "task_id must look like t-3")
    _require(task["agent"] in AGENT_TYPES, f"unknown agent '{task['agent']}'")
    _require(task["type"] == AGENT_TYPES[task["agent"]],
             f"type must be '{AGENT_TYPES[task['agent']]}' for {task['agent']}")
    expected_version = CONTRACT_VERSIONS[task["agent"]]
    _require(task["contract_version"] == expected_version,
             f"contract_version must be {expected_version} for {task['agent']}")

    inputs = task["inputs"]
    if task["agent"] == "planner":
        _keys(inputs, "inputs", PLANNER_INPUT_REQUIRED, PLANNER_INPUT_ALLOWED)
        _validate_ticket(inputs["ticket"], inputs["ticket_id"])
        clarifications = inputs.get("clarifications", [])
        _require(isinstance(clarifications, list) and all(_non_empty_str(c) for c in clarifications),
                 "clarifications must be a list of non-empty strings")
        _keys(inputs["repo_ref"], "repo_ref", {"branch", "base"})
    else:
        # repair_context is a BUILDER-only field: the Planner and Tester contracts reject it.
        _keys(inputs, "inputs", INPUT_REQUIRED,
              INPUT_ALLOWED if task["agent"] == "builder" else INPUT_REQUIRED)
        _keys(inputs["task_spec"], "task_spec", {"id", "title", "acceptance"})
        _require(isinstance(inputs["task_spec"]["acceptance"], list), "acceptance must be a list")
        _keys(inputs["repo_ref"], "repo_ref", {"branch", "base"})
        repair = inputs.get("repair_context")
        if repair is not None:
            _keys(repair, "repair_context", {"attempt", "defects"})
            _require(repair["attempt"] in (2, 3), "repair attempt must be 2 or 3")
            _require(isinstance(repair["defects"], list), "defects must be a list")
            for defect in repair["defects"]:
                _validate_defect(defect)

    _keys(task["constraints"], "constraints", set(), CONSTRAINT_KEYS)
    budget = task["budget"]
    _keys(budget, "budget", BUDGET_KEYS)
    _require(_is_int(budget["max_tokens"]) and budget["max_tokens"] >= 1,
             "budget.max_tokens must be an integer >= 1")
    _require(_is_number(budget["max_seconds"]) and budget["max_seconds"] > 0,
             "budget.max_seconds must be a positive number")

    if task["agent"] in ("builder", "tester"):
        _validate_strict_input_rules(task)
    return True


def _validate_ticket(ticket, ticket_id):
    _keys(ticket, "ticket", TICKET_REQUIRED, TICKET_ALLOWED)
    _require(ticket["ticket_id"] == ticket_id, "ticket.ticket_id must equal inputs.ticket_id")
    _require(_non_empty_str(ticket["ticket_id"]) and len(ticket["ticket_id"]) <= 64,
             "ticket_id must be a non-empty string of at most 64 characters")
    _require(_non_empty_str(ticket["title"]) and len(ticket["title"]) <= 300,
             "ticket.title must be a non-empty string of at most 300 characters")
    _require(isinstance(ticket.get("description", ""), str) and len(ticket.get("description", "")) <= 20000,
             "ticket.description must be a string of at most 20,000 characters")
    _require(ticket.get("source") is None or isinstance(ticket["source"], str),
             "ticket.source must be a string")


def _validate_defect(defect):
    _keys(defect, "defect", DEFECT_KEYS, DEFECT_KEYS | {"file", "line"})
    _require(defect["severity"] in SEVERITIES,
             f"defect severity must be one of {sorted(SEVERITIES)}")


def _safe_relative_path(path):
    """No absolute paths, drive letters, '..' segments, or NUL bytes."""
    if path.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", path) or "\x00" in path:
        return False
    return ".." not in re.split(r"[\\/]", path)


def _validate_strict_input_rules(task):
    """BUILDER_CONTRACT.md and TESTER_CONTRACT.md: every field required, acceptance non-empty."""
    spec, ref = task["inputs"]["task_spec"], task["inputs"]["repo_ref"]
    for field in ("id", "title"):
        _require(_non_empty_str(spec[field]), f"task_spec.{field} must be a non-empty string")
    _require(spec["acceptance"] and all(_non_empty_str(a) for a in spec["acceptance"]),
             "task_spec.acceptance must be a non-empty list of non-empty strings")
    for field in ("branch", "base"):
        _require(_non_empty_str(ref[field]), f"repo_ref.{field} must be a non-empty string")
    c = task["constraints"]
    _require(CONSTRAINT_KEYS <= set(c), f"constraints must include {sorted(CONSTRAINT_KEYS)}")
    _require(_is_int(c["max_iterations"]) and c["max_iterations"] >= 0,
             "max_iterations must be an integer >= 0")
    _require(isinstance(c["no_new_dependencies"], bool), "no_new_dependencies must be a boolean")
    _require(isinstance(c["allowed_paths"], list) and c["allowed_paths"]
             and all(_non_empty_str(p) for p in c["allowed_paths"]),
             "allowed_paths must be a non-empty list of strings")
    for path in c["allowed_paths"]:
        _require(_safe_relative_path(path),
                 f"allowed_paths entry '{path}' must be a relative path without '..'")


def validate_result(result, task):
    """The manager uses this to check an agent's answer before trusting it."""
    _keys(result, "result", RESULT_KEYS)
    _require(result["contract_version"] == task["contract_version"],
             "result must echo the contract_version of its task")
    _require(result["run_id"] == task["run_id"], "result belongs to a different run")
    _require(result["task_id"] == task["task_id"], "result belongs to a different task")
    _require(result["agent"] == task["agent"], "result came from a different agent")
    _require(result["status"] in ALLOWED_STATUSES, f"invalid status '{result['status']}'")
    _keys(result["outputs"], "outputs", set(OUTPUT_DEFAULTS[task["agent"]]))
    _require(isinstance(result["artifacts"], list), "artifacts must be a list")
    for artifact in result["artifacts"]:
        _keys(artifact, "artifact", {"type", "uri"})
    extra_metrics = PLANNER_METRIC_EXTRA if task["agent"] == "planner" else set()
    _keys(result["metrics"], "metrics", METRIC_KEYS, METRIC_KEYS | extra_metrics)
    metrics = result["metrics"]
    _require(_is_int(metrics.get("llm_calls", 0)) and metrics.get("llm_calls", 0) >= 0,
             "metrics.llm_calls must be an integer >= 0")
    _require(_is_int(metrics["iterations"]) and metrics["iterations"] >= 0,
             "metrics.iterations must be an integer >= 0")
    _require(_is_int(metrics["tokens"]) and metrics["tokens"] >= 0,
             "metrics.tokens must be an integer >= 0")
    _require(_is_number(metrics["seconds"]) and metrics["seconds"] >= 0,
             "metrics.seconds must be a number >= 0")
    _require(isinstance(result["errors"], list), "errors must be a list")
    for error in result["errors"]:
        _keys(error, "error", {"code", "message"})
        _require(_non_empty_str(error["code"]) and _non_empty_str(error["message"]),
                 "error code and message must be non-empty strings")

    succeeded = result["status"] == "succeeded"
    _require(not (succeeded and result["errors"]), "a succeeded result must have no errors")
    if task["agent"] == "builder":
        _validate_builder_result(result, succeeded)
    if task["agent"] == "tester":
        _validate_tester_result(result, succeeded)
    if task["agent"] == "planner":
        _validate_planner_result(result)
    return True


def _validate_planner_result(result):
    """The Planner's hand-off to the Builder: builder_tasks, in build order (the manager checks the order)."""
    out = result["outputs"]
    _require(isinstance(out["plan"], dict), "plan must be an object")
    _require(isinstance(out["open_questions"], list)
             and all(isinstance(q, str) for q in out["open_questions"]),
             "open_questions must be a list of strings")
    _require(isinstance(out["builder_tasks"], list), "builder_tasks must be a list")
    for item in out["builder_tasks"]:
        _keys(item, "builder_task", {"task_spec", "depends_on"},
              {"task_spec", "depends_on", "ticket_id", "story_id", "paths", "test"})
        _keys(item["task_spec"], "builder_task.task_spec", {"id", "title", "acceptance"})
        _require(isinstance(item["task_spec"]["acceptance"], list),
                 "builder_task.task_spec.acceptance must be a list")
        _require(isinstance(item["depends_on"], list) and all(isinstance(d, str) for d in item["depends_on"]),
                 "builder_task.depends_on must be a list of task ids")
        _require(isinstance(item.get("paths", []), list), "builder_task.paths must be a list")


def _validate_builder_result(result, succeeded):
    """BUILDER_CONTRACT.md: what success requires, and that failures explain themselves."""
    if not succeeded:
        _require(result["errors"], "a non-succeeded builder result must explain itself in errors")
        return
    out = result["outputs"]
    _require(_non_empty_str(out["branch"]), "a succeeded builder result needs a branch")
    _require(isinstance(out["commit"], str) and COMMIT_ID.fullmatch(out["commit"]),
             "a succeeded builder result needs the full 40-character commit id")
    kinds = {a["type"] for a in result["artifacts"]}
    _require({ARTIFACT_DIFF, ARTIFACT_CHECK_REPORT} <= kinds,
             "a succeeded builder result needs a diff and a check_report artifact")


def _validate_tester_result(result, succeeded):
    """TESTER CONTRACT (frozen): TESTER_CONTRACT.md section 5, the verdict is folded into the status."""
    for artifact in result["artifacts"]:
        _require(artifact["type"] in TESTER_ARTIFACT_KINDS,
                 f"unknown tester artifact type '{artifact['type']}'")
    defects = result["outputs"]["defects"]
    _require(isinstance(defects, list), "defects must be a list")
    for defect in defects:
        _validate_defect(defect)
    if succeeded:
        _require(not any(d["severity"] in ("critical", "high") for d in defects),
                 "a succeeded tester result cannot carry a critical or high defect")
        kinds = {a["type"] for a in result["artifacts"]}
        _require({ARTIFACT_TEST_REPORT, ARTIFACT_DEFECT_LIST} <= kinds,
                 "a succeeded tester result needs a test_report and a defect_list artifact")
        return
    _require(result["errors"], "a non-succeeded tester result must explain itself in errors")
    if result["status"] == "failed" and defects:
        _require(result["errors"][0]["code"] == "defects_found",
                 "a failed result with defects must start with the error code defects_found")


def tester_contract_surface():
    """Everything the Tester team and our manager agree on, as plain data (TESTER CONTRACT).
    tests/frozen/tester_contract.json holds the agreed copy; a test fails if this drifts.
    After the freeze, changing it needs an RFC and an ADR on both sides (docs/contract-freeze.md)."""
    return {
        "agent": "tester",
        "type": AGENT_TYPES["tester"],
        "version": CONTRACT_VERSIONS["tester"],
        "statuses": sorted(ALLOWED_STATUSES),
        "task_keys": sorted(TASK_KEYS),
        "input_keys": {"required": sorted(INPUT_REQUIRED), "optional": []},  # no repair_context
        "constraint_keys": sorted(CONSTRAINT_KEYS),
        "budget_keys": sorted(BUDGET_KEYS),
        "result_keys": sorted(RESULT_KEYS),
        "output_keys": sorted(OUTPUT_DEFAULTS["tester"]),
        "metric_keys": sorted(METRIC_KEYS),
        "defect_keys": {"required": sorted(DEFECT_KEYS), "optional": ["file", "line"]},
        "severities": sorted(SEVERITIES),
        "artifact_kinds": sorted(TESTER_ARTIFACT_KINDS),
        "artifacts_required_on_success": sorted([ARTIFACT_TEST_REPORT, ARTIFACT_DEFECT_LIST]),
        "error_code_that_triggers_a_builder_retry": "defects_found",
    }