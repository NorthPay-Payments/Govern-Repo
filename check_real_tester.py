"""Try Team 3's REAL Tester and say plainly what happened.

    python check_real_tester.py ../Target_Repo
    python check_real_tester.py ../Target_Repo --module some.other.module   # any module with run(task, repo_path, config)

What it does, in order:
  1. Calls the Tester ONCE, handing it exactly what the manager hands it: a clean clone of main with the
     Builder's patch applied but NOT committed, plus the trusted config (approval, artifacts_dir, base commit).
  2. Judges the answer against our contract and our rules: it followed the contract, it did not commit, its
     reports exist, and any generated tests are safe and apply cleanly.
  3. Runs a whole ticket through the manager (stand-in Planner and Builder, the real Tester in the middle).

Every line of the report is PASS, FAIL or INFO. PASS means the Tester behaves the way the manager relies on.
It says nothing about how GOOD the Tester's tests are: that is Team 3's to judge.

Exit codes: 0 all checks passed, 1 something failed, 2 could not even start (not installed, no repo, no git).
Nothing here touches your Target_Repo or your audit log: it works on copies and in temporary folders.
"""
import argparse
import contextlib
import importlib
import importlib.metadata
import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime, timezone

import audit
import sandbox
from adapters.planner import PlannerAdapter
from agents import builder as stand_in_builder, planner as stand_in_planner
from contract import ARTIFACT_DIFF, ARTIFACT_GENERATED_TESTS, ContractError, find_artifact, make_task, validate_result
from guardrails import check_scope, secret_scan_patch

PASS, FAIL, INFO = "PASS", "FAIL", "INFO"

INSTALL_HELP = ('pip install "git+https://github.com/NorthPay-Payments/Test-Repo.git@COMMIT_ID"\n'
                "       (ask Team 3 which commit or tag to use; leave out @COMMIT_ID to get the latest)")

N_HANDOFF = "built what the manager hands the Tester"
N_BUDGET = "answers within its budget"
N_CRASH = "runs without crashing"
N_CONTRACT = "result follows the contract"
N_COMMIT = "did not commit anything itself (only the manager commits)"
N_FILES = "every artifact it listed exists under artifacts_dir"
N_TESTS = "generated tests are safe and apply cleanly"
N_ROUTE = "what the manager does with its answer"
N_REACHED = "the manager reached the real Tester"
N_ALL_CONTRACT = "every result it returned followed the contract"
N_NO_CRASH = "no crashes during the whole ticket"
N_OUTCOME = "ticket outcome with the stand-in Planner and Builder"
N_ROUTES = "how the manager routed each answer"

SPEC = {"id": "NP-101-T1", "title": "Add the refund function",
        "acceptance": ["WHEN a refund exceeds the refundable balance THE SYSTEM SHALL return 422"]}
REF = {"branch": "feature/np-101", "base": "main"}
EARLIER_DEFECT = [{"id": "D1", "severity": "high",
                   "description": "smoke check: pretend the first attempt had a defect"}]
WHAT_HAPPENS = {
    "commit": "goes on: commits the Builder's diff and the Tester's generated tests, then the next task",
    "retry_builder": "sends the Tester's defects back to the Builder (a normal, healthy outcome)",
    "human": "stops the run and flags it HUMAN_ATTENTION_NEEDED",
    "stop": "stops the run (the Tester itself failed)",
}


class SetupError(Exception):
    """Something on OUR side stopped the check from even starting."""


def step(name, status, detail=""):
    return {"name": name, "status": status, "detail": detail}


def _orchestrator():
    """Import the manager. The Tester is chosen HERE, so the NORTHPAY_TESTER switch must not interfere."""
    saved = os.environ.get("NORTHPAY_TESTER")
    os.environ["NORTHPAY_TESTER"] = "fake"
    try:
        import orchestrator
    finally:
        if saved is None:
            os.environ.pop("NORTHPAY_TESTER", None)
        else:
            os.environ["NORTHPAY_TESTER"] = saved
    return orchestrator


def _call(fn, args, seconds):
    """Call fn(*args), waiting at most `seconds`. Returns (kind, value, elapsed): kind is ok, crash or timeout."""
    pool = ThreadPoolExecutor(max_workers=1)
    started = time.time()
    try:
        future = pool.submit(fn, *args)
        try:
            return "ok", future.result(timeout=seconds), time.time() - started
        except FutureTimeout:
            if not future.done():
                return "timeout", None, time.time() - started
            return "crash", f"{type(future.exception()).__name__}: {future.exception()}", time.time() - started
        except Exception as e:  # noqa: BLE001 - whatever the Tester raised, we report it
            return "crash", f"{type(e).__name__}: {e}", time.time() - started
    finally:
        pool.shutdown(wait=False)  # a hung Tester must not hold the check up


def _generated_tests_step(orch, repo, patch, artifacts, result):
    uri = find_artifact(result, ARTIFACT_GENERATED_TESTS)
    if not uri:
        return step(N_TESTS, INFO, "it returned no generated_tests artifact (allowed: only the reports are required)")
    try:
        tests_patch = sandbox.read_artifact(artifacts, uri)
    except (OSError, RuntimeError) as e:
        return step(N_TESTS, FAIL, f"cannot read it: {e}")
    paths = sandbox.patch_paths(tests_patch)
    problems = check_scope(paths, orch.CONSTRAINTS) + secret_scan_patch(tests_patch)
    problems += [f"{p}: the Tester may only add files under tests/" for p in paths if not p.startswith("tests/")]
    review = sandbox.clone_workspace(repo)
    try:  # exactly what the manager does: the Builder's diff first, then the Tester's tests on top
        sandbox.apply_patch(review, patch)
        sandbox.apply_patch(review, tests_patch)
    except RuntimeError as e:
        problems.append(f"does not apply on top of the Builder's diff: {str(e)[:200]}")
    finally:
        sandbox.destroy_workspace(review)
    if problems:
        return step(N_TESTS, FAIL, "; ".join(problems))
    return step(N_TESTS, PASS, f"adds {paths}")


def _single_call_checks(orch, repo_src, tester_run, seconds, cleanup):
    """Call the Tester once, the way the manager does. Returns (steps, kind)."""
    steps = []
    artifacts = tempfile.mkdtemp(prefix="check_artifacts_")
    cleanup.append(lambda: shutil.rmtree(artifacts, ignore_errors=True))
    repo = sandbox.prepare_repo(repo_src)
    cleanup.append(lambda: sandbox.destroy_workspace(repo))
    approval = {"gate": "PLAN_APPROVAL", "run_id": "run-1", "approved": True,
                "approved_by": "check_real_tester",
                "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "why": "smoke check"}
    config = orch.make_config(approval, sandbox.head_commit(repo), artifacts)

    build_task = make_task("run-1", "t-1", "builder", "NP-101", SPEC, REF, orch.CONSTRAINTS,
                           orch.AGENT_BUDGETS["builder"], {"attempt": 2, "defects": EARLIER_DEFECT})
    built = stand_in_builder.run(build_task, repo, config)
    if built["status"] != "succeeded":
        raise SetupError("the stand-in Builder could not make the patch, so nothing was tested. "
                         + "; ".join(e["message"] for e in built["errors"]))
    patch = sandbox.read_artifact(artifacts, find_artifact(built, ARTIFACT_DIFF))
    workspace = sandbox.clone_workspace(repo)
    cleanup.append(lambda: sandbox.destroy_workspace(workspace))
    sandbox.apply_patch(workspace, patch)
    steps.append(step(N_HANDOFF, PASS, "a clean clone of main with the Builder's patch applied, not committed: "
                                       f"{sandbox.patch_paths(patch)}"))

    budget = {**orch.AGENT_BUDGETS["tester"], "max_seconds": seconds}
    task = make_task("run-1", "t-2", "tester", "NP-101", SPEC, REF, orch.CONSTRAINTS, budget)
    kind, value, elapsed = _call(tester_run, (task, workspace, config), seconds)

    steps.append(step(N_BUDGET, FAIL if kind == "timeout" else PASS,
                      f"no answer after {seconds:g}s: the manager would record agent_timeout" if kind == "timeout"
                      else f"answered in {elapsed:.1f}s (limit {seconds:g}s)"))
    if kind == "timeout":
        steps.append(step(N_CRASH, INFO, "not known: it never answered"))
        return steps, kind
    if kind == "crash":
        steps.append(step(N_CRASH, FAIL, f"it raised {value} (the manager would record agent_error)"))
        return steps, kind
    steps.append(step(N_CRASH, PASS))

    try:
        head = sandbox.head_commit(workspace)
        committed = head != config["base_commit"]
        steps.append(step(N_COMMIT, FAIL if committed else PASS,
                          f"its workspace moved to commit {head[:7]}: only the manager may commit" if committed else ""))
    except Exception as e:  # noqa: BLE001
        steps.append(step(N_COMMIT, FAIL, f"could not read its workspace afterwards: {e}"))

    try:
        validate_result(value, task)
    except ContractError as e:
        shape = {k: value.get(k) for k in ("status", "errors")} if isinstance(value, dict) else repr(value)[:200]
        steps.append(step(N_CONTRACT, FAIL, f"{e}. What it returned: {shape}"))
        steps.append(step("the checks that need a valid answer", INFO, "skipped"))
        return steps, kind
    steps.append(step(N_CONTRACT, PASS, f"status {value['status']}"))

    missing = []
    for artifact in value["artifacts"]:
        try:
            sandbox.read_artifact(artifacts, artifact["uri"])
        except (OSError, RuntimeError) as e:
            missing.append(f"{artifact['type']} ({artifact['uri']}): {e}")
    steps.append(step(N_FILES, FAIL if missing else PASS,
                      "; ".join(missing) if missing else f"{len(value['artifacts'])} listed, all readable"))
    steps.append(_generated_tests_step(orch, repo, patch, artifacts, value))

    route = orch.route_tester(value)
    first = value["errors"][0]["code"] if value["errors"] else None
    steps.append(step(N_ROUTE, INFO, f"status {value['status']}"
                      + (f" ({first})" if first else "") + f": the manager {WHAT_HAPPENS[route]}"))
    return steps, kind


def _full_run_checks(orch, repo_src, tester_run, seconds):
    """Run one whole ticket through the manager with the real Tester in the middle."""
    calls = []

    def recorder(task, repo_path, config):
        try:
            result = tester_run(task, repo_path, config)
        except Exception as e:  # noqa: BLE001
            calls.append({"task": task, "error": f"{type(e).__name__}: {e}"})
            raise
        calls.append({"task": task, "result": result})
        return result

    reports, log_dir = tempfile.mkdtemp(prefix="check_reports_"), tempfile.mkdtemp(prefix="check_log_")
    saved = {"agents": dict(orch.AGENTS), "root": orch.ARTIFACTS_ROOT, "log": audit.AUDIT_FILE,
             "seconds": orch.AGENT_BUDGETS["tester"]["max_seconds"],
             "interactive": os.environ.pop("NORTHPAY_INTERACTIVE", None)}
    orch.AGENTS["planner"] = PlannerAdapter(stand_in_planner.run_native).run
    orch.AGENTS["builder"] = stand_in_builder.run
    orch.AGENTS["tester"] = recorder
    orch.ARTIFACTS_ROOT = reports
    orch.AGENT_BUDGETS["tester"]["max_seconds"] = seconds
    audit.AUDIT_FILE = os.path.join(log_dir, "audit_log.jsonl")
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            outcome = orch.run_ticket("run-77", "NP-101", "Add partial refunds", repo_src)["outcome"]
    finally:
        orch.AGENTS.clear()
        orch.AGENTS.update(saved["agents"])
        orch.ARTIFACTS_ROOT = saved["root"]
        audit.AUDIT_FILE = saved["log"]
        orch.AGENT_BUDGETS["tester"]["max_seconds"] = saved["seconds"]
        if saved["interactive"] is not None:
            os.environ["NORTHPAY_INTERACTIVE"] = saved["interactive"]
        shutil.rmtree(reports, ignore_errors=True)
        shutil.rmtree(log_dir, ignore_errors=True)

    steps = []
    if not calls:
        steps.append(step(N_REACHED, FAIL, f"the run ended ({outcome}) before the Tester was called"))
    else:
        steps.append(step(N_REACHED, PASS, f"{len(calls)} call(s)"))
        crashes = [c["error"] for c in calls if "error" in c]
        steps.append(step(N_NO_CRASH, FAIL if crashes else PASS, "; ".join(crashes[:2])))
        problems, routes = [], []
        for c in calls:
            if "result" not in c:
                continue
            try:
                validate_result(c["result"], c["task"])
                routes.append(orch.route_tester(c["result"]))
            except ContractError as e:
                problems.append(f"call {c['task']['task_id']}: {e}")
        returned = sum("result" in c for c in calls)
        if not returned:
            steps.append(step(N_ALL_CONTRACT, INFO, "it never returned an answer"))
        else:
            steps.append(step(N_ALL_CONTRACT, FAIL if problems else PASS,
                              "; ".join(problems[:2]) if problems else f"{returned} answer(s) checked"))
        if routes:
            steps.append(step(N_ROUTES, INFO, ", ".join(routes)))
    steps.append(step(N_OUTCOME, PASS if outcome == "done" else INFO, outcome))
    return steps


def run_checks(repo_src, tester_run, tester_seconds=None, full_run=True):
    """Judge `tester_run` (a function run(task, repo_path, config)). Returns a list of steps."""
    orch = _orchestrator()
    seconds = tester_seconds or orch.AGENT_BUDGETS["tester"]["max_seconds"]
    cleanup = []
    try:
        steps, kind = _single_call_checks(orch, repo_src, tester_run, seconds, cleanup)
        if full_run and kind == "ok":
            steps += _full_run_checks(orch, repo_src, tester_run, seconds)
        elif full_run:
            steps.append(step("whole-ticket run", INFO, "skipped: the single call above already went wrong"))
        return steps
    finally:
        for clean in reversed(cleanup):
            clean()


def render(steps, header):
    bar = "=" * 72
    lines = [bar, "REPORT FOR THE TESTER TEAM",
             "Team 4's check of the real Tester: what the manager did and what came back", bar, *header, ""]
    for s in steps:
        lines.append(f"[{s['status']}] {s['name']}")
        if s["detail"]:
            lines.append("       " + s["detail"].replace("\n", "\n       "))
    failed = sum(s["status"] == FAIL for s in steps)
    lines += ["", "-" * 72,
              "RESULT: ALL CHECKS PASSED" if not failed else f"RESULT: {failed} CHECK(S) FAILED",
              "PASS means the Tester behaves the way the manager relies on. It does not judge how good its tests",
              "are: that is Team 3's to judge. INFO lines are context, not problems.", bar]
    return "\n".join(lines)


def _package_info(module_name):
    """Best effort: which installed package and commit this module came from (useful when pinning)."""
    top = module_name.split(".")[0]
    try:
        names = importlib.metadata.packages_distributions().get(top, [])
        if not names:
            return "not installed through pip (running from a folder?)"
        dist = importlib.metadata.distribution(names[0])
        text = f"{names[0]} {dist.version}"
        direct = dist.read_text("direct_url.json")
        commit = (json.loads(direct).get("vcs_info") or {}).get("commit_id") if direct else None
        return text + (f", commit {commit[:12]}" if commit else "")
    except Exception:  # noqa: BLE001
        return "unknown"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Try Team 3's real Tester and report what happened.")
    parser.add_argument("repo", nargs="?", default=os.environ.get("NORTHPAY_REPO", "../Target_Repo"),
                        help="the Target_Repo to test against (default: ../Target_Repo)")
    parser.add_argument("--module", default="tester_agent.adapter", help="where the Tester's run() lives")
    parser.add_argument("--seconds", type=float, default=None, help="how long the Tester may take per call")
    parser.add_argument("--no-full-run", action="store_true", help="only the single call, not a whole ticket")
    args = parser.parse_args(argv)

    if not os.path.isfile(os.path.join(args.repo, "app.py")):
        print(f"Could not find the NorthPay repo at '{args.repo}' (looking for app.py in it).")
        print("Usage: python check_real_tester.py path/to/Target_Repo")
        return 2
    try:
        module = importlib.import_module(args.module)
        tester_run = module.run
    except Exception as e:  # noqa: BLE001 - say what is wrong, whatever it is
        print(f"Cannot get run() from '{args.module}': {type(e).__name__}: {e}\n")
        print("Install it in THIS Python environment first, for example:")
        print(f"    {INSTALL_HELP}")
        print("Then check it imports:  python -c \"from tester_agent.adapter import run; print(run)\"")
        return 2
    if not shutil.which("git"):
        print("git was not found on PATH. The manager needs git to build the Tester's workspace.")
        return 2

    orch = _orchestrator()
    seconds = args.seconds or orch.AGENT_BUDGETS["tester"]["max_seconds"]
    header = [f"when        : {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
              f"Tester      : {args.module} ({getattr(module, '__file__', 'no file')})",
              f"package     : {_package_info(args.module)}",
              f"tested on   : {os.path.abspath(args.repo)} (a copy: the original is never changed)",
              f"environment : Python {sys.version.split()[0]}; git found; "
              f"gitleaks {'found' if shutil.which('gitleaks') else 'not found (Team 3 lists it as a tool it may use)'}",
              f"budget      : {orch.AGENT_BUDGETS['tester']['max_tokens']} tokens, {seconds:g} seconds per call"]
    try:
        steps = run_checks(args.repo, tester_run, seconds, full_run=not args.no_full_run)
    except SetupError as e:
        print(f"The check could not start: {e}")
        return 2
    print(render(steps, header))
    return 1 if any(s["status"] == FAIL for s in steps) else 0


if __name__ == "__main__":
    sys.exit(main())
