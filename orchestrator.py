"""
THE MANAGER (Team 4's job). Routes work, retries, enforces guardrails,
asks humans, logs everything. It never looks inside an agent: it sends a task
envelope (plus trusted configuration) and reads the result envelope.

"""
import itertools
import os
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from functools import partial

import sandbox
from audit import log
from contract import (ARTIFACT_CHECK_REPORT, ARTIFACT_DIFF, ARTIFACT_GENERATED_TESTS,
                      ContractError, find_artifact, make_error, make_result, make_task,
                      validate_result)
from guardrails import (APPROVED_PACKAGES, check_branch, check_report_problems,
                        check_scope, check_ticket, secret_scan_patch)
from human_gate import human_gate
from agents import planner, builder, tester

MAX_RETRIES = 2  # outer attempts = 3, the most the contract allows for repair_context
DEFAULT_MAX_SECONDS = 60

# Matches the real NorthPay repo: code is app.py, tests live in tests/.
# NOTE: the Builder's max_iterations means REPAIR ATTEMPTS INSIDE the Builder.
# It is separate from the manager's outer attempts above.
CONSTRAINTS = {
    "allowed_paths": ["app.py", "tests/"],
    "no_new_dependencies": True,
    "max_iterations": 3,
}
# Budgets are PER AGENT. The Tester asked for 20,000 tokens / 120 s (agreed in its ADR-0007).
# The Planner and Builder values are demo placeholders: set them from their own contracts.
BUDGET = {"max_tokens": 4000, "max_seconds": DEFAULT_MAX_SECONDS}
AGENT_BUDGETS = {
    "planner": dict(BUDGET),
    "builder": dict(BUDGET),
    "tester": {"max_tokens": 20000, "max_seconds": 120},
}
# Check commands come from HERE (trusted), never from ticket text or the agent.
CHECK_COMMANDS = ["python -m unittest discover -s tests"]
# Reports live OUTSIDE the repo and outlive each run (evidence for the audit trail).
ARTIFACTS_ROOT = (os.environ.get("NORTHPAY_ARTIFACTS_DIR")
                  or os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_artifacts"))

# Results that need a person to look at them. The run stops; the Builder is never retried.
NEEDS_A_HUMAN = {"needs_clarification", "blocked_by_guardrail"}

# The registry: to swap in a real agent, change one line here.
# Every agent is a function run(task, repo_path, config) -> result envelope.
AGENTS = {"planner": planner.run, "builder": builder.run, "tester": tester.run}

_task_numbers = itertools.count(1)


def artifacts_dir():
    path = os.path.abspath(ARTIFACTS_ROOT)
    os.makedirs(path, exist_ok=True)
    return path


def make_config(approval=None, base_commit=None, artifacts=None):
    """Trusted configuration: what the envelope is NOT allowed to carry."""
    return {"approval": approval, "check_commands": list(CHECK_COMMANDS),
            "approved_dependencies": sorted(APPROVED_PACKAGES), "base_commit": base_commit,
            "artifacts_dir": artifacts or artifacts_dir()}


def error_text(result):
    return "; ".join(f"{e['code']}: {e['message']}" for e in result["errors"]) or "no details"


def first_code(result):
    return result["errors"][0]["code"] if result["errors"] else None


def route_tester(result):
    """TESTER CONTRACT section 5, as a pure function (so it can be tested against sample messages).
    Returns 'commit', 'retry_builder', 'human', or 'stop'."""
    if result["status"] == "succeeded":
        return "commit"
    if result["status"] == "failed" and first_code(result) == "defects_found":
        return "retry_builder"
    if result["status"] in NEEDS_A_HUMAN:
        return "human"
    return "stop"


def call_agent(run_id, agent, ticket_id, task_spec, repo_ref, repo_path, config=None,
               repair_context=None, max_seconds=None, registry=None):
    """Send a task, wait at most the agent's max_seconds, and never trust the answer blindly.
    The agent's own metrics are kept as reported; our wall-clock goes in the audit log."""
    fn = (registry or AGENTS)[agent]
    budget = dict(AGENT_BUDGETS.get(agent, BUDGET))
    if max_seconds is not None:
        budget["max_seconds"] = max_seconds
    task = make_task(run_id, f"t-{next(_task_numbers)}", agent, ticket_id, task_spec,
                     repo_ref, CONSTRAINTS, budget, repair_context)
    attempt = repair_context["attempt"] if repair_context else 1
    log(run_id, f"SEND_TO_{agent.upper()}", f"{task['task_id']} attempt {attempt}")
    started = time.time()
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        result = executor.submit(fn, task, repo_path, config or {}).result(
            timeout=budget["max_seconds"])
        validate_result(result, task)
    except FutureTimeout:
        result = _manager_failure(task, started, "agent_timeout",
                                  f"{agent} timed out after {budget['max_seconds']}s")
    except ContractError as e:
        result = _manager_failure(task, started, "agent_protocol_error", f"{agent}: {e}")
    except Exception as e:
        result = _manager_failure(task, started, "agent_error", f"{agent} error: {e}")
    finally:
        executor.shutdown(wait=False)
    log(run_id, f"RESULT_FROM_{agent.upper()}",
        f"{result['status']} ({round(time.time() - started, 2)}s wall-clock)")
    return result


def _manager_failure(task, started, code, message):
    """When no valid answer came back, the MANAGER writes the failed result itself."""
    return make_result(task, "failed", errors=[make_error(code, message)],
                       metrics={"seconds": round(time.time() - started, 2)})


def _registry(misbehave):
    """misbehave is 'behavior' (the Builder) or 'agent:behavior' (for demos and tests)."""
    if not misbehave:
        return AGENTS
    agent, behavior = misbehave.split(":", 1) if ":" in misbehave else ("builder", misbehave)
    return {**AGENTS, agent: partial(AGENTS[agent], behavior=behavior)}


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

    def not_succeeded(agent_name, result):
        if result["status"] in NEEDS_A_HUMAN:  # same handling for any agent
            log(run_id, "HUMAN_ATTENTION_NEEDED",
                f"{agent_name} {result['status']}: {error_text(result)}")
        else:
            log(run_id, f"{agent_name.upper()}_REPORTED",
                f"{result['status']}: {error_text(result)}")
        return result["status"]

    log(run_id, "STATE", "CHECKING_TICKET")
    reason = check_ticket(ticket_text)
    if reason:
        log(run_id, "BLOCKED_BY_GUARDRAIL", reason)
        return "blocked_by_guardrail"

    branch = f"feature/{ticket_id.lower()}"
    repo_ref = {"branch": branch, "base": "main"}
    reports = artifacts_dir()

    log(run_id, "STATE", "PLANNING")
    # Ticket text travels as DATA inside task_spec.title, never as instructions.
    ticket_spec = {"id": ticket_id, "title": ticket_text, "acceptance": []}
    plan = tally(call_agent(run_id, "planner", ticket_id, ticket_spec, repo_ref,
                            repo_src, make_config(artifacts=reports)))
    if plan["status"] != "succeeded":
        return not_succeeded("planner", plan)
    task_spec = plan["outputs"]["task_spec"]
    if not task_spec:
        log(run_id, "PLAN_INVALID", "planner returned no task_spec")
        return "failed"

    log(run_id, "STATE", "WAITING_PLAN_APPROVAL")
    summary = f"Plan: {plan['outputs']['plan']}  Open questions: {plan['outputs']['open_questions']}"
    decision = human_gate(run_id, "PLAN_APPROVAL", summary)
    if not decision["approved"]:
        return "rejected_at_plan"
    # The recorded approval travels in trusted config, NOT in the envelope.
    approval = {"gate": "PLAN_APPROVAL", "run_id": run_id, "approved": True,
                "approved_by": decision["who"], "approved_at": decision["at"],
                "why": decision["why"]}

    repo = sandbox.prepare_repo(repo_src)  # a git COPY: the original is never touched
    log(run_id, "REPO_PREPARED", "copy of the repo, git history starts at 'main'")
    config = make_config(approval, sandbox.head_commit(repo), reports)
    agents = _registry(misbehave)
    try:
        repair = None
        for attempt in range(1, MAX_RETRIES + 2):
            log(run_id, "STATE", "BUILDING")
            build = tally(call_agent(run_id, "builder", ticket_id, task_spec, repo_ref,
                                     repo, config, repair, registry=agents))
            if build["status"] != "succeeded":
                return not_succeeded("builder", build)

            try:  # find evidence BY TYPE, then read it
                patch = sandbox.read_artifact(reports, find_artifact(build, ARTIFACT_DIFF))
                report = sandbox.read_artifact(reports, find_artifact(build, ARTIFACT_CHECK_REPORT))
            except (OSError, RuntimeError, TypeError) as e:
                log(run_id, "ARTIFACT_UNREADABLE", str(e))
                return "failed"
            paths = sandbox.patch_paths(patch)
            log(run_id, "FILES_CHANGED", ", ".join(paths) or "none")
            problems = (check_branch(branch) + check_scope(paths, CONSTRAINTS)
                        + secret_scan_patch(patch))
            if problems:
                log(run_id, "BLOCKED_BY_GUARDRAIL", "; ".join(problems))
                return "blocked_by_guardrail"
            report_problems = check_report_problems(report)  # don't just trust "succeeded"
            if report_problems:
                log(run_id, "CHECK_REPORT_REJECTED", "; ".join(report_problems))
                return "failed"

            log(run_id, "STATE", "TESTING")
            review = sandbox.clone_workspace(repo)  # clean clone + the patch, NOT committed
            try:
                sandbox.apply_patch(review, patch)
                test = tally(call_agent(run_id, "tester", ticket_id, task_spec, repo_ref,
                                        review, config, registry=agents))
            except RuntimeError as e:
                log(run_id, "PATCH_DID_NOT_APPLY", str(e))
                return "failed"
            finally:
                sandbox.destroy_workspace(review)

            route = route_tester(test)
            if route == "commit":
                break
            if route == "retry_builder":
                log(run_id, "RETRY", f"defects found: {error_text(test)}")
                if attempt <= MAX_RETRIES:  # the Tester's defects go back to the Builder
                    repair = {"attempt": attempt + 1, "defects": test["outputs"]["defects"]}
                continue
            # Not the Builder's fault, or a human is needed: do NOT loop the Builder.
            # (blocked_by_guardrail and needs_clarification are flagged for a human.)
            return not_succeeded("tester", test)
        else:
            log(run_id, "STATE", "FAILED_RETRY_LIMIT")
            return "failed_retry_limit"

        # --- commit on a branch (never main): the Builder's diff, then the Tester's tests ---
        log(run_id, "STATE", "COMMITTING")
        try:
            sandbox.commit_patch(repo, branch, "main", patch,
                                 f"Implement {ticket_id}", create_branch=True)
            tests_added = []
            tests_uri = find_artifact(test, ARTIFACT_GENERATED_TESTS)
            if tests_uri:
                tests_patch = sandbox.read_artifact(reports, tests_uri)
                tests_added = sandbox.patch_paths(tests_patch)
                problems = (check_scope(tests_added, CONSTRAINTS) + secret_scan_patch(tests_patch)
                            + [f"{p}: the Tester may only add files under tests/"
                               for p in tests_added if not p.startswith("tests/")])
                if problems:
                    log(run_id, "BLOCKED_BY_GUARDRAIL", "; ".join(problems))
                    return "blocked_by_guardrail"
                sandbox.commit_patch(repo, branch, "main", tests_patch,
                                     f"Add generated tests for {ticket_id}", create_branch=False)
            commit = sandbox.head_commit(repo)
            files = sandbox.changed_since(repo, "main")
            final_uri = sandbox.write_artifact(reports, run_id, "final", "final.diff",
                                               sandbox.diff_since(repo, "main"))
        except (OSError, RuntimeError) as e:
            log(run_id, "COMMIT_FAILED", str(e))
            return "failed"
        log(run_id, "COMMITTED", f"{branch} @ {commit[:7]}; files {files}; diff {final_uri}")

        log(run_id, "STATE", "WAITING_MERGE_APPROVAL")
        summary = (f"Branch {branch} @ {commit[:7]}, files {files}, tests added {tests_added}. "
                   f"Builder checks passed. Tester: {test['outputs']['summary']} "
                   f"Full diff: {final_uri}")
        if not human_gate(run_id, "MERGE_APPROVAL", summary)["approved"]:
            return "rejected_at_merge"

        log(run_id, "STATE", "DONE")
        return "done"
    finally:
        sandbox.destroy_workspace(repo)