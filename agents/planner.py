"""PLANNER AGENT (Team 1's job). Fake version 
"""
import json
import os
import re

NATIVE_VERSION = "0.1"
PLANS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "planner", "plans")

TASK_KEYS = {"contract_version", "run_id", "task_id", "agent", "type", "inputs"}
OPTIONAL_TASK_KEYS = {"constraints", "budget"}
INPUT_KEYS = {"ticket", "repo_ref", "clarifications"}
TICKET_KEYS = {"ticket_id", "title", "description", "source"}
REPO_REF_KEYS = {"path", "url", "branch"}
CONSTRAINT_KEYS = {"max_iterations", "read_paths", "approved_dependencies"}
BUDGET_KEYS = {"max_tokens", "max_seconds"}


def builder_tasks(plan):
    """Same logic as Team 1's handoff.py: every task as the Builder's {id, title, acceptance}, in build order."""
    stories = [s for e in plan["epics"] for s in e["stories"]]
    story_tasks = {s["id"]: [t["id"] for t in s["tasks"]] for s in stories}
    items = {}
    for story in stories:
        inherited = [t for dep in story.get("depends_on", []) for t in story_tasks.get(dep, [])]
        for task in story["tasks"]:
            items[task["id"]] = {
                "task_spec": {"id": task["id"], "title": task["title"],
                              "acceptance": list(story["acceptance"])},
                "ticket_id": plan["ticket_id"], "story_id": story["id"],
                "depends_on": list(dict.fromkeys(inherited + task.get("depends_on", []))),
                "paths": list(task.get("paths", [])), "test": task.get("test")}
    ordered, done, pending = [], set(), list(items)
    while pending:
        ready = next((t for t in pending
                      if all(d in done or d not in items for d in items[t]["depends_on"])), None)
        if ready is None:
            ordered += [items[t] for t in pending]
            break
        pending.remove(ready)
        done.add(ready)
        ordered.append(items[ready])
    return ordered


def _canned_plan(ticket_id, title):
    first, second = f"{ticket_id}-T1", f"{ticket_id}-T2"
    story = lambda sid, text, acceptance, deps, tasks: {  # noqa: E731
        "id": sid, "title": text, "text": text, "acceptance": acceptance, "depends_on": deps,
        "points": 3, "points_rationale": "small", "covers": [], "tasks": tasks}
    return {
        "ticket_id": ticket_id, "summary": title, "assumptions": [], "external_dependencies": [],
        "risks": [], "open_questions": ["Are refunds allowed after 90 days?"],
        "epics": [{"id": "E1", "title": title, "stories": [
            story("S1", "Refund endpoint",
                  ["WHEN a refund exceeds the refundable balance THE SYSTEM SHALL return 422"], [],
                  [{"id": first, "title": "Add the refund function", "description": "",
                    "test": "boundary tests", "paths": ["app.py"], "depends_on": []}]),
            story("S2", "Refund records",
                  ["WHEN a refund is within the refundable balance THE SYSTEM SHALL record it"], ["S1"],
                  [{"id": second, "title": "Record accepted refunds", "description": "",
                    "test": "record test", "paths": ["app.py", "tests/"], "depends_on": []}])]}]}


def _result(task, status, outputs=None, errors=None):
    return {"contract_version": NATIVE_VERSION, "run_id": task.get("run_id"),
            "task_id": task.get("task_id"), "agent": "planner", "status": status,
            "outputs": outputs or {}, "artifacts": [],
            "metrics": {"iterations": 1, "tokens": 0, "seconds": 0.0, "llm_calls": 0},
            "errors": errors or []}


def _invalid(task, message):
    return _result(task if isinstance(task, dict) else {}, "failed",
                   errors=[{"code": "INVALID_ENVELOPE", "message": message}])


def _check_native_task(task):
    """Reject anything outside Team 1's schema, like their real service (unknown fields are errors)."""
    if not isinstance(task, dict):
        return "task must be an object"
    missing = TASK_KEYS - set(task)
    extra = set(task) - TASK_KEYS - OPTIONAL_TASK_KEYS
    if missing or extra:
        return f"task keys: missing {sorted(missing)}, unknown {sorted(extra)}"
    if task["contract_version"] != NATIVE_VERSION:
        return "unsupported contract_version"
    if task["agent"] != "planner" or task["type"] != "plan_ticket":
        return "agent must be planner and type plan_ticket"
    inputs = task["inputs"]
    if not isinstance(inputs, dict) or "ticket" not in inputs or set(inputs) - INPUT_KEYS:
        return "inputs must have a ticket and only ticket, repo_ref, clarifications"
    if set(inputs["ticket"]) - TICKET_KEYS or not {"ticket_id", "title"} <= set(inputs["ticket"]):
        return "ticket must have ticket_id and title, and only ticket_id, title, description, source"
    if set(inputs.get("repo_ref") or {}) - REPO_REF_KEYS:
        return "repo_ref may only have path, url, branch"
    if set(task.get("constraints") or {}) - CONSTRAINT_KEYS:
        return "constraints may only have max_iterations, read_paths, approved_dependencies"
    if set(task.get("budget") or {}) - BUDGET_KEYS:
        return "budget may only have max_tokens, max_seconds"
    return None


def run_native(task, behavior="normal", artifacts_dir=None):
    problem = _check_native_task(task)
    if problem:
        return _invalid(task, problem)
    ticket = task["inputs"]["ticket"]
    ticket_id = ticket["ticket_id"]
    clarified = bool(task["inputs"].get("clarifications"))

    if behavior == "blocked":
        return _result(task, "blocked_by_guardrail", {
            "guardrail_findings": [{"rule": "RT-4", "flag": "prompt_injection"}],
            "escalate_to_human": True, "summary_markdown": "Ticket blocked by a guardrail."})
    if behavior == "ambiguous" and not clarified:
        return _result(task, "needs_clarification", {
            "open_questions": ["Which currency should refunds use?"],
            "analysis": {}, "summary_markdown": "Blocking ambiguities."})

    if behavior == "recorded":
        match = re.match(r"NP-\d+", ticket_id)
        path = os.path.join(PLANS_DIR, f"{match.group(0)}.json") if match else ""
        if not os.path.isfile(path):
            return _result(task, "failed", errors=[{
                "code": "PLAN_INVALID", "message": f"no recorded plan for {ticket_id}"}])
        with open(path, encoding="utf-8") as f:
            plan = json.load(f)
        plan["ticket_id"] = ticket_id
    else:
        plan = _canned_plan(ticket_id, ticket["title"][:80])
    return _result(task, "succeeded", {
        "plan": plan, "builder_tasks": builder_tasks(plan),
        "summary_markdown": plan.get("summary", ""), "open_questions": plan.get("open_questions", []),
        "analysis": {}, "validation_warnings": [], "guardrail_findings": [],
        "repo_context_files": [], "prompt_version": "fake-1", "model": "fake"})