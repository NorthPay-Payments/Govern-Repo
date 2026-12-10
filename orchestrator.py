"""
THE MANAGER (Team 4's job). Routes work, retries, enforces guardrails,
asks humans, logs everything. It never looks inside an agent: it sends a task
envelope (plus trusted configuration) and reads the result envelope.

Flow for one ticket:
  check ticket -> Planner (through its adapter) -> check the plan -> HUMAN GATE 1
  -> for EACH task the Planner listed, in order, each one on top of the last:
        (Builder -> manager verifies the diff AND the check report
         -> Tester on a clean clone with the diff applied -> route on its result) x up to 3
        -> commit the Builder's diff, then the Tester's generated tests
  -> HUMAN GATE 2 (merge) once, with every task's commit listed

How the Tester's result is routed (TESTER_CONTRACT.md, section 5):
  succeeded                          -> commit, then the next task (or the merge gate)
  failed + first code defects_found  -> the change has bugs: back to the Builder with the defects
  failed + any other code            -> the Tester itself broke: stop the run
  needs_clarification                -> a human has to look: stop and flag it
  blocked_by_guardrail               -> a human has to look: stop and flag it (same as above)
Neither of the last two ever retries the Builder. Both keep their own status as the outcome,
so the evaluation report can still count guardrail catches separately.
"""
import itertools
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from functools import partial

import audit
import memory
import pull_request
import sandbox
from adapters.planner import PlannerAdapter, cli_transport
from audit import log
from contract import (ARTIFACT_CHECK_REPORT, ARTIFACT_DIFF, ARTIFACT_GENERATED_TESTS,
                      ContractError, find_artifact, make_error, make_result, make_task,
                      validate_result)
from guardrails import (APPROVED_PACKAGES, check_branch, check_patch_readable,
                        check_report_problems, check_scope, check_ticket, secret_scan_patch)
from human_gate import human_gate
from agents import planner as fake_planner, builder, tester

MAX_RETRIES = 2  # outer attempts per task = 3, the most the contract allows for repair_context
MAX_TASKS = 12   # a plan bigger than this goes back to a human instead of burning budget
DEFAULT_MAX_SECONDS = 60

# Matches the real NorthPay repo: code is app.py, tests live in tests/.
# NOTE: the Builder's max_iterations means REPAIR ATTEMPTS INSIDE the Builder.
# It is separate from the manager's outer attempts above.
# The Planner's suggested `paths` NEVER widen this: they are only logged.
CONSTRAINTS = {
    "allowed_paths": ["app.py", "tests/"],
    "no_new_dependencies": True,
    "max_iterations": 3,
}
# Budgets are PER AGENT. The Tester asked for 20,000 tokens / 120 s (agreed in its ADR-0007).
# The Planner and Builder values are demo placeholders: set them from their own contracts.
BUDGET = {"max_tokens": 4000, "max_seconds": DEFAULT_MAX_SECONDS}
AGENT_BUDGETS = {
    # Team 1's README: the real Planner needs at least 30,000 tokens and 300 s (a Gemini run uses 3,700 to 6,800
    # tokens, and waiting out overload retries has taken 322 s). With less it stops with budget_exceeded.
    "planner": {"max_tokens": 30000, "max_seconds": 300},
    # Team 3 reports 30,000 tokens and 300 s worked in their local run with a live model; the old 4,000 / 60 s is far
    # too small for a live Gemini call (prompt with repo context + retries), so the real Builder would stop at once.
    "builder": {"max_tokens": 30000, "max_seconds": 300},
    "tester": {"max_tokens": 20000, "max_seconds": 120},
}
# Check commands come from HERE (trusted), never from ticket text or the agent.
CHECK_COMMANDS = ["python -m unittest discover -s tests"]
# Reports live OUTSIDE the repo and outlive each run (evidence for the audit trail).
ARTIFACTS_ROOT = (os.environ.get("NORTHPAY_ARTIFACTS_DIR")
                  or os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_artifacts"))

# Results that need a person to look at them. The run stops; the Builder is never retried.
NEEDS_A_HUMAN = {"needs_clarification", "blocked_by_guardrail"}


def _planner_agent():
    """The fake Planner by default. Set NORTHPAY_PLANNER_COMMAND to run Team 1's real program instead
    (for example 'python -m planner.cli'); NORTHPAY_PLANNER_LLM picks its model (default: mock)."""
    command = os.environ.get("NORTHPAY_PLANNER_COMMAND")
    transport = (cli_transport(command, llm=os.environ.get("NORTHPAY_PLANNER_LLM", "mock"))
                 if command else fake_planner.run_native)
    return PlannerAdapter(transport).run


def _tester_agent():
    """The stand-in Tester by default. Set the environment variable NORTHPAY_TESTER=real to use Team 3's package:
        pip install "git+https://github.com/NorthPay-Payments/Test-Repo.git@COMMIT_ID"
    Their function has the same signature as ours: run(task, repo_path, config) -> result."""
    choice = os.environ.get("NORTHPAY_TESTER", "fake").strip().lower()
    if choice not in ("fake", "real"):
        raise ValueError(f"NORTHPAY_TESTER must be 'fake' or 'real', not {choice!r} (a typo would silently "
                         "run the stand-in and make you think you tested the real one).")
    if choice == "fake":
        return tester.run
    try:
        from tester_agent.adapter import run as tester_run
    except ImportError as e:
        raise RuntimeError(
            "NORTHPAY_TESTER=real, but Team 3's package is not installed in this Python. Run:\n"
            '  pip install "git+https://github.com/NorthPay-Payments/Test-Repo.git@COMMIT_ID"\n'
            "(ask Team 3 for the commit; check you activated the same virtual environment)\n"
            f"(the import said: {e})") from e
    return tester_run


# The registry: to swap in a real agent, change one line here.
# Every agent is a function run(task, repo_path, config) -> OUR standard result envelope.
def _builder_agent():
    """The stand-in Builder by default. Set the environment variable NORTHPAY_BUILDER=real to use Team 2's package
    (through our adapter, because their Builder is a class with a different call shape):
        pip install "git+https://github.com/NorthPay-Payments/Build-Repo.git@COMMIT_ID"
    Today their agent only has a deterministic MOCK model: it proves the plumbing, not real code writing."""
    choice = os.environ.get("NORTHPAY_BUILDER", "fake").strip().lower()
    if choice not in ("fake", "real"):
        raise ValueError(f"NORTHPAY_BUILDER must be 'fake' or 'real', not {choice!r}.")
    if choice == "fake":
        return builder.run
    try:
        import builder_agent.agent  # noqa: F401  (only to fail early with a clear message)
    except ImportError as e:
        raise RuntimeError(
            "NORTHPAY_BUILDER=real, but Team 2's package is not installed in this Python. Run:\n"
            '  pip install "git+https://github.com/NorthPay-Payments/Build-Repo.git@COMMIT_ID"\n'
            "(ask Team 2 for the repo URL and commit; check you activated the same virtual environment)\n"
            f"(the import said: {e})") from e
    from adapters.builder import BuilderAdapter
    return BuilderAdapter().run


AGENTS = {"planner": _planner_agent(), "builder": _builder_agent(), "tester": _tester_agent()}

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


MAX_DEFECTS_LOGGED = 10
MAX_DEFECT_TEXT = 240


def describe_defect(defect):
    """One readable line for the audit trail: id, severity, where, and what is wrong (cut to a sane length)."""
    where = str(defect.get("file") or "?")
    if defect.get("line") is not None:
        where += f":{defect['line']}"
    text = " ".join(str(defect.get("description") or "").split())
    if len(text) > MAX_DEFECT_TEXT:
        text = text[:MAX_DEFECT_TEXT - 3] + "..."
    return f"{defect.get('id', '?')} [{defect.get('severity', '?')}] {where}: {text}"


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


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def ticket_from_text(ticket_id, text, source=None):
    """A ticket object from plain text. The text stays DATA all the way down."""
    lines = text.strip().splitlines()
    ticket = {"ticket_id": ticket_id, "title": (lines[0] if lines else ticket_id)[:300],
              "description": text[:20000]}
    if source:
        ticket["source"] = source
    return ticket


def plan_problems(tasks):
    """Check the Planner's builder_tasks BEFORE spending any Builder time on them."""
    if not tasks:
        return ["the Planner returned no builder_tasks"]
    problems = []
    if len(tasks) > MAX_TASKS:
        problems.append(f"{len(tasks)} tasks is more than the {MAX_TASKS} we build in one run")
    ids = [t["task_spec"]["id"] for t in tasks]
    for position, item in enumerate(tasks):
        spec = item["task_spec"]
        if ids.count(spec["id"]) > 1 and ids.index(spec["id"]) == position:
            problems.append(f"task id {spec['id']} appears more than once")
        not_yet_built = set(ids[position:])  # itself and everything after it
        for dep in item["depends_on"]:
            if dep in not_yet_built:
                problems.append(f"{spec['id']} depends on {dep}, which is not built before it")
        try:  # can this become a valid Builder task? (non-empty acceptance, and so on)
            make_task("run-0", "t-0", "builder", "X", spec, {"branch": "feature/x", "base": "main"},
                      CONSTRAINTS, BUDGET)
        except ContractError as e:
            problems.append(f"{spec['id']}: {e}")
    return problems


def call_agent(run_id, agent, ticket_id, task_spec, repo_ref, repo_path, config=None,
               repair_context=None, max_seconds=None, registry=None, ticket=None,
               clarifications=None):
    """Send a task, wait at most the agent's max_seconds, and never trust the answer blindly.
    The agent's own metrics are kept as reported; our wall-clock goes in the audit log."""
    fn = (registry or AGENTS)[agent]
    budget = dict(AGENT_BUDGETS.get(agent, BUDGET))
    if max_seconds is not None:
        budget["max_seconds"] = max_seconds
    task = make_task(run_id, f"t-{next(_task_numbers)}", agent, ticket_id, task_spec,
                     repo_ref, CONSTRAINTS, budget, repair_context, ticket, clarifications)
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


def run_ticket(run_id, ticket_id, ticket_text, repo_src, misbehave=None, ticket=None,
               clarifications=None):
    print(f"\n{'=' * 60}\nRUN {run_id}: {ticket_id}\n{'=' * 60}")
    started = time.time()
    stats = {"tokens": 0}
    ticket = ticket or ticket_from_text(ticket_id, ticket_text)
    if clarifications is None and memory.enabled():  # earlier human answers for this ticket (DATA, never orders)
        clarifications = memory.recalled_clarifications(ticket["ticket_id"]) or None
        if clarifications:
            log(run_id, "MEMORY_RECALLED", f"{len(clarifications)} earlier human answer(s) for {ticket['ticket_id']}")
    outcome = _run(run_id, ticket, repo_src, misbehave, stats, clarifications)
    memory.remember("outcome", ticket["ticket_id"], f"run ended: {outcome}", run_id=run_id)
    return {"outcome": outcome, "seconds": round(time.time() - started, 2),
            "tokens": stats["tokens"]}


class _Run:
    """Everything one ticket run needs to remember."""

    def __init__(self, run_id, ticket, repo, agents, stats, approval, reports, integration):
        self.run_id, self.ticket, self.repo = run_id, ticket, repo
        self.agents, self.stats, self.approval = agents, stats, approval
        self.reports, self.integration = reports, integration

    def tally(self, result):
        self.stats["tokens"] += result["metrics"]["tokens"]
        return result

    def not_succeeded(self, agent_name, result):
        if result["status"] in NEEDS_A_HUMAN:  # same handling for any agent
            log(self.run_id, "HUMAN_ATTENTION_NEEDED",
                f"{agent_name} {result['status']}: {error_text(result)}")
        else:
            log(self.run_id, f"{agent_name.upper()}_REPORTED",
                f"{result['status']}: {error_text(result)}")
        return result["status"]

    def build_task(self, item, index, base):
        """Build ONE task on top of everything built so far. Returns a dict on success,
        or a string (the run's outcome) when the run must stop."""
        run_id, ticket_id, spec = self.run_id, self.ticket["ticket_id"], item["task_spec"]
        work_branch = f"{self.integration}-task-{index}"
        repo_ref = {"branch": work_branch, "base": base}
        # The base commit moves forward after every finished task.
        config = make_config(self.approval, sandbox.head_commit(self.repo), self.reports)
        repair = None
        previous_patch = None
        for attempt in range(1, MAX_RETRIES + 2):
            log(run_id, "STATE", "BUILDING")
            build = self.tally(call_agent(run_id, "builder", ticket_id, spec, repo_ref, self.repo,
                                          config, repair, registry=self.agents))
            if build["status"] != "succeeded":
                return self.not_succeeded("builder", build)

            try:  # find evidence BY TYPE, then read it
                patch = sandbox.read_artifact(self.reports, find_artifact(build, ARTIFACT_DIFF))
                report = sandbox.read_artifact(self.reports,
                                               find_artifact(build, ARTIFACT_CHECK_REPORT))
            except (OSError, RuntimeError, TypeError) as e:
                log(run_id, "ARTIFACT_UNREADABLE", str(e))
                return "failed"
            paths = sandbox.patch_paths(patch)
            log(run_id, "FILES_CHANGED", ", ".join(paths) or "none")
            problems = (check_branch(work_branch) + check_scope(paths, CONSTRAINTS)
                        + check_patch_readable(patch, paths) + secret_scan_patch(patch))
            if problems:
                log(run_id, "BLOCKED_BY_GUARDRAIL", "; ".join(problems))
                return "blocked_by_guardrail"
            if attempt > 1 and patch == previous_patch:
                # The Builder was told what is wrong and sent back exactly what it sent before: another round
                # would cost tokens and change nothing. Stop and let a person look.
                log(run_id, "NO_PROGRESS", f"attempt {attempt}: the Builder returned the same patch as attempt "
                                           f"{attempt - 1}, so retrying cannot help")
                log(run_id, "STATE", "FAILED_RETRY_LIMIT")
                return "failed_retry_limit"
            previous_patch = patch
            report_problems = check_report_problems(report)  # don't just trust "succeeded"
            if report_problems:
                log(run_id, "CHECK_REPORT_REJECTED", "; ".join(report_problems))
                return "failed"

            log(run_id, "STATE", "TESTING")
            review = sandbox.clone_workspace(self.repo)  # clean clone + the patch, NOT committed
            try:
                sandbox.apply_patch(review, patch)
                test = self.tally(call_agent(run_id, "tester", ticket_id, spec, repo_ref, review,
                                             config, registry=self.agents))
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
                defects = test["outputs"]["defects"]
                for defect in defects[:MAX_DEFECTS_LOGGED]:
                    log(run_id, "DEFECT", describe_defect(defect))
                if len(defects) > MAX_DEFECTS_LOGGED:
                    log(run_id, "DEFECT", f"... and {len(defects) - MAX_DEFECTS_LOGGED} more")
                if attempt <= MAX_RETRIES:  # the Tester's defects go back to the Builder
                    repair = {"attempt": attempt + 1, "defects": test["outputs"]["defects"]}
                continue
            # Not the Builder's fault, or a human is needed: do NOT loop the Builder.
            # (blocked_by_guardrail and needs_clarification are flagged for a human.)
            return self.not_succeeded("tester", test)
        else:
            log(run_id, "STATE", "FAILED_RETRY_LIMIT")
            return "failed_retry_limit"

        # --- commit on the ticket's branch (never main): the Builder's diff, then the Tester's tests ---
        log(run_id, "STATE", "COMMITTING")
        try:
            sandbox.commit_patch(self.repo, self.integration, "main", patch,
                                 f"{ticket_id} {spec['id']}: {spec['title']}"[:200],
                                 create_branch=(index == 1))
            tests_added = []
            tests_uri = find_artifact(test, ARTIFACT_GENERATED_TESTS)
            if tests_uri:
                tests_patch = sandbox.read_artifact(self.reports, tests_uri)
                tests_added = sandbox.patch_paths(tests_patch)
                problems = (check_scope(tests_added, CONSTRAINTS) + check_patch_readable(tests_patch, tests_added)
                            + secret_scan_patch(tests_patch)
                            + [f"{p}: the Tester may only add files under tests/"
                               for p in tests_added if not p.startswith("tests/")])
                if problems:
                    log(run_id, "BLOCKED_BY_GUARDRAIL", "; ".join(problems))
                    return "blocked_by_guardrail"
                sandbox.commit_patch(self.repo, self.integration, "main", tests_patch,
                                     f"Add generated tests for {spec['id']}"[:200],
                                     create_branch=False)
            commit = sandbox.head_commit(self.repo)
        except (OSError, RuntimeError) as e:
            log(run_id, "COMMIT_FAILED", str(e))
            return "failed"
        log(run_id, "COMMITTED", f"task {spec['id']} @ {commit[:7]}; files {paths}; tests {tests_added}")
        return {"id": spec["id"], "title": spec["title"], "commit": commit, "files": paths,
                "tests_added": tests_added, "tester": test["outputs"]["summary"],
                "assumptions": list(build["outputs"].get("assumptions", []))}


def _run(run_id, ticket, repo_src, misbehave, stats, clarifications=None):
    ticket_id = ticket["ticket_id"]
    agents = _registry(misbehave)

    log(run_id, "STATE", "CHECKING_TICKET")
    reason = check_ticket(f"{ticket['title']}\n{ticket.get('description', '')}")
    if reason:
        log(run_id, "BLOCKED_BY_GUARDRAIL", reason)
        return "blocked_by_guardrail"

    integration = f"feature/{slug(ticket_id)}"
    reports = artifacts_dir()
    probe = _Run(run_id, ticket, None, agents, stats, None, reports, integration)

    log(run_id, "STATE", "PLANNING")
    plan = probe.tally(call_agent(run_id, "planner", ticket_id, None,
                                  {"branch": integration, "base": "main"}, repo_src,
                                  make_config(artifacts=reports), registry=agents,
                                  ticket=ticket, clarifications=clarifications))
    if plan["status"] != "succeeded":
        return probe.not_succeeded("planner", plan)

    tasks = plan["outputs"]["builder_tasks"]
    problems = plan_problems(tasks)
    if problems:
        log(run_id, "PLAN_INVALID", "; ".join(problems))
        return "failed"
    planned = sorted({p for t in tasks for p in t.get("paths", [])})
    outside = [p for p in planned if check_scope([p], CONSTRAINTS)]
    if outside:  # logged, never obeyed: only OUR policy decides where the Builder may write
        log(run_id, "PLAN_PATHS_IGNORED",
            f"planned paths outside our allowed paths {CONSTRAINTS['allowed_paths']}: {outside}")

    log(run_id, "STATE", "WAITING_PLAN_APPROVAL")
    listing = "; ".join(f"{t['task_spec']['id']} {t['task_spec']['title']}" for t in tasks)
    summary = (f"{len(tasks)} task(s), built in this order: {listing}. "
               f"Open questions: {plan['outputs']['open_questions']}")
    decision = human_gate(run_id, "PLAN_APPROVAL", summary, ticket_id=ticket_id)
    if not decision["approved"]:
        return "rejected_at_plan"
    # The recorded approval travels in trusted config, NOT in the envelope.
    approval = {"gate": "PLAN_APPROVAL", "run_id": run_id, "approved": True,
                "approved_by": decision["who"], "approved_at": decision["at"],
                "why": decision["why"]}

    repo = sandbox.prepare_repo(repo_src)  # a git COPY: the original is never touched
    log(run_id, "REPO_PREPARED", "copy of the repo, git history starts at 'main'")
    run = _Run(run_id, ticket, repo, agents, stats, approval, reports, integration)
    try:
        finished, base = [], "main"
        for index, item in enumerate(tasks, start=1):
            log(run_id, "STATE", f"TASK {index} OF {len(tasks)}: {item['task_spec']['id']}")
            outcome = run.build_task(item, index, base)
            if isinstance(outcome, str):
                return outcome
            finished.append(outcome)
            base = integration  # the next task builds on top of this one

        try:
            commit = sandbox.head_commit(repo)
            files = sandbox.changed_since(repo, "main")
            final_uri = sandbox.write_artifact(reports, run_id, "final", "final.diff",
                                               sandbox.diff_since(repo, "main"))
        except (OSError, RuntimeError) as e:
            log(run_id, "COMMIT_FAILED", str(e))
            return "failed"
        log(run_id, "COMMITTED", f"{integration} @ {commit[:7]}; {len(finished)} task(s); diff {final_uri}")

        log(run_id, "STATE", "WAITING_MERGE_APPROVAL")
        per_task = "; ".join(f"{t['id']} @ {t['commit'][:7]} ({t['tester']})" for t in finished)
        summary = (f"Branch {integration} @ {commit[:7]}, {len(finished)} task(s): {per_task}. "
                   f"Files {files}. Full diff: {final_uri}")
        merge = human_gate(run_id, "MERGE_APPROVAL", summary, ticket_id=ticket_id)
        if not merge["approved"]:
            return "rejected_at_merge"

        try:  # the reviewer-ready text for the pull request; a problem writing it must not undo an approved run
            body = pull_request.render(run_id, ticket, integration, commit, finished, files,
                                       plan["outputs"]["open_questions"], approval, merge, final_uri,
                                       tokens=stats["tokens"], audit_file=audit.AUDIT_FILE)
            uri = sandbox.write_artifact(reports, run_id, "final", "pull_request.md", body)
            log(run_id, "PR_DESCRIPTION_WRITTEN", uri)
        except (OSError, KeyError, TypeError) as e:
            log(run_id, "PR_DESCRIPTION_FAILED", str(e))

        log(run_id, "STATE", "DONE")
        return "done"
    finally:
        sandbox.destroy_workspace(repo)