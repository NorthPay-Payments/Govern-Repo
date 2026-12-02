"""
THE MANAGER (Team 4's job). Routes work, retries, enforces guardrails,
asks humans, logs everything. It never looks inside an agent: it sends a task
envelope and reads the result envelope.

Flow for one ticket:
  check ticket -> Planner -> HUMAN GATE 1 -> (Builder -> manager checks the patch
  -> Tester on a clean clone with the patch applied) x up to 3 -> HUMAN GATE 2
"""
import itertools
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from functools import partial

import sandbox
from audit import log
from contract import make_result, make_task, validate_result
from guardrails import check_branch, check_scope, check_ticket, secret_scan_patch
from human_gate import human_gate
from agents import planner, builder, tester

MAX_RETRIES = 2  # outer attempts = 3, the most the contract allows for repair_context
DEFAULT_MAX_SECONDS = 60

# Matches the real NorthPay repo: code is app.py, tests live in tests/.
CONSTRAINTS = {
    "allowed_paths": ["app.py", "tests/"],
    "no_new_dependencies": True,
    "max_iterations": 3,
}
BUDGET = {"max_tokens": 4000, "max_seconds": DEFAULT_MAX_SECONDS}

# The registry: to swap in a real agent, change one line here.
# Every agent is a function run(task, repo_path) -> result envelope.
AGENTS = {"planner": planner.run, "builder": builder.run, "tester": tester.run}

_task_numbers = itertools.count(1)


def call_agent(run_id, agent, ticket_id, task_spec, repo_ref, repo_path,
               repair_context=None, max_seconds=DEFAULT_MAX_SECONDS, registry=None):
    """Send a task, wait at most max_seconds, and never trust the answer blindly."""
    fn = (registry or AGENTS)[agent]
    task = make_task(run_id, f"t-{next(_task_numbers)}", agent, ticket_id, task_spec,
                     repo_ref, CONSTRAINTS, {**BUDGET, "max_seconds": max_seconds},
                     repair_context)
    attempt = repair_context["attempt"] if repair_context else 1
    log(run_id, f"SEND_TO_{agent.upper()}", f"{task['task_id']} attempt {attempt}")
    started = time.time()
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        result = executor.submit(fn, task, repo_path).result(timeout=max_seconds)
        validate_result(result, task)
    except FutureTimeout:
        result = make_result(task, "failed",
                             errors=[f"{agent} timed out after {max_seconds}s"])
    except Exception as e:
        result = make_result(task, "failed", errors=[f"{agent} error: {e}"])
    finally:
        executor.shutdown(wait=False)
    result["metrics"]["seconds"] = round(time.time() - started, 2)
    log(run_id, f"RESULT_FROM_{agent.upper()}", result["status"])
    return result


def run_ticket(run_id, ticket_id, ticket_text, repo_src, misbehave=None):
    print(f"\n{'=' * 60}\nRUN {run_id}: {ticket_id}\n{'=' * 60}")
    started = time.time()
    stats = {"tokens": 0}
    outcome = _run(run_id, ticket_id, ticket_text, repo_src, misbehave, stats)
    return {"outcome": outcome, "seconds": round(time.time() - started, 2),
            "tokens": stats["tokens"]}


def _run(run_id, ticket_id, ticket_text, repo_src, misbehave, stats):
    def tally(result):
        stats["tokens"] += result["metrics"]["tokens"]
        return result

    log(run_id, "STATE", "CHECKING_TICKET")
    reason = check_ticket(ticket_text)
    if reason:
        log(run_id, "BLOCKED_BY_GUARDRAIL", reason)
        return "blocked_by_guardrail"

    branch = f"feature/{ticket_id.lower()}"
    repo_ref = {"branch": branch, "base": "main"}

    log(run_id, "STATE", "PLANNING")
    # Ticket text travels as DATA inside task_spec.title, never as instructions.
    ticket_spec = {"id": ticket_id, "title": ticket_text, "acceptance": []}
    plan = tally(call_agent(run_id, "planner", ticket_id, ticket_spec, repo_ref, repo_src))
    if plan["status"] != "succeeded":
        return plan["status"]
    task_spec = plan["outputs"]["task_spec"]
    if not task_spec:
        log(run_id, "PLAN_INVALID", "planner returned no task_spec")
        return "failed"

    log(run_id, "STATE", "WAITING_PLAN_APPROVAL")
    summary = f"Plan: {plan['outputs']['plan']}  Open questions: {plan['outputs']['open_questions']}"
    if not human_gate(run_id, "PLAN_APPROVAL", summary):
        return "rejected_at_plan"

    repo = sandbox.prepare_repo(repo_src)  # a git COPY: the original is never touched
    log(run_id, "REPO_PREPARED", "copy of the repo, git history starts at 'main'")
    builders = {**AGENTS, "builder": partial(AGENTS["builder"], behavior=misbehave)} \
        if misbehave else AGENTS
    try:
        repair = None
        for attempt in range(1, MAX_RETRIES + 2):
            log(run_id, "STATE", "BUILDING")
            build = tally(call_agent(run_id, "builder", ticket_id, task_spec, repo_ref,
                                     repo, repair, registry=builders))
            if build["status"] != "succeeded":
                return build["status"]

            if not build["artifacts"]:
                log(run_id, "BUILD_INVALID", "builder succeeded but returned no patch")
                return "failed"
            patch = sandbox.read_artifact(repo, build["artifacts"][0]["uri"])
            paths = sandbox.patch_paths(patch)
            log(run_id, "FILES_CHANGED", ", ".join(paths) or "none")
            problems = (check_branch(branch) + check_scope(paths, CONSTRAINTS)
                        + secret_scan_patch(patch))
            if problems:
                log(run_id, "BLOCKED_BY_GUARDRAIL", "; ".join(problems))
                return "blocked_by_guardrail"

            log(run_id, "STATE", "TESTING")
            review = sandbox.clone_workspace(repo)  # clean clone + the patch
            try:
                sandbox.apply_patch(review, patch)
                test = tally(call_agent(run_id, "tester", ticket_id, task_spec, repo_ref, review))
            except RuntimeError as e:
                log(run_id, "PATCH_DID_NOT_APPLY", str(e))
                return "failed"
            finally:
                sandbox.destroy_workspace(review)
            if test["status"] == "succeeded":
                break
            log(run_id, "RETRY", f"tests failed: {test['errors']}")
            if attempt <= MAX_RETRIES:  # Tester's defects become the Builder's repair_context
                repair = {"attempt": attempt + 1, "defects": test["outputs"]["defects"]}
        else:
            log(run_id, "STATE", "FAILED_RETRY_LIMIT")
            return "failed_retry_limit"

        log(run_id, "STATE", "WAITING_MERGE_APPROVAL")
        summary = (f"Branch {branch}, commit {build['outputs']['commit'][:7]}, files {paths}, "
                   f"tests: {test['outputs']['summary']} ({test['outputs']['tests_run']} run), "
                   f"patch: {build['artifacts'][0]['uri']}")
        if not human_gate(run_id, "MERGE_APPROVAL", summary):
            return "rejected_at_merge"

        log(run_id, "STATE", "DONE")
        return "done"
    finally:
        sandbox.destroy_workspace(repo)