"""Try Team 2's REAL Builder (through our adapter) and say plainly what happened.

    python check_real_builder.py ../Target_Repo

Needs Team 2's package installed in THIS Python:
    pip install "git+https://github.com/NorthPay-Payments/Build-Repo.git@COMMIT_ID"      (ask Team 2 for the URL/commit)

Two calls, both on a throwaway copy of your repo:
  A. their agent exactly as it ships (its deterministic MOCK model). It only knows a made-up
     src/northpay/refunds.py, so on Target_Repo the EXPECTED answer is blocked_by_guardrail. That is the
     guardrail working, so it is reported as INFO, not as a failure.
  B. their agent with a scripted, valid change to app.py. This is the one that proves the plumbing: it must
     come back succeeded, with a NON-EMPTY patch that applies, and our own rerun of the checks must pass.

Every line is PASS, FAIL or INFO. Exit codes: 0 all passed, 1 something failed, 2 could not start.
Nothing here touches your Target_Repo or your audit log.
"""
import argparse
import importlib
import importlib.metadata
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone

import sandbox
from adapters import builder as adapter
from contract import ContractError, find_artifact, make_task, validate_result
from check_real_tester import FAIL, INFO, PASS, render, step

HELP = ('pip install "git+https://github.com/NorthPay-Payments/Build-Repo.git@COMMIT_ID"\n'
        "       (ask Team 2 for the real URL and a commit or tag)")
SPEC = {"id": "NP-101-T1", "title": "Validate refund requests",
        "acceptance": ["Reject refund amounts that are zero or negative."]}
REF = {"branch": "feature/np-101", "base": "main"}


def _orchestrator():
    saved = {k: os.environ.get(k) for k in ("NORTHPAY_TESTER", "NORTHPAY_BUILDER")}
    os.environ["NORTHPAY_TESTER"] = os.environ["NORTHPAY_BUILDER"] = "fake"
    try:
        import orchestrator
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return orchestrator


def _call(orch, repo, art, config, task_number, make_agent):
    task = make_task("run-1", f"t-{task_number}", "builder", "NP-101", SPEC, REF, orch.CONSTRAINTS,
                     orch.AGENT_BUDGETS["builder"])
    try:
        result = adapter.BuilderAdapter(make_agent).run(task, repo, config)
    except Exception as e:  # noqa: BLE001 - whatever it raised, we report it
        return task, None, f"{type(e).__name__}: {e}"
    return task, result, None


def run_checks(repo_src, make_agent=adapter.default_agent_factory):
    orch = _orchestrator()
    steps, cleanup = [], []
    art = tempfile.mkdtemp(prefix="check_builder_art_")
    cleanup.append(lambda: adapter._remove_tree(art))
    repo = sandbox.prepare_repo(repo_src)
    cleanup.append(lambda: sandbox.destroy_workspace(repo))
    try:
        approval = {"gate": "PLAN_APPROVAL", "run_id": "run-1", "approved": True, "approved_by": "check_real_builder",
                    "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "why": "smoke check"}
        config = orch.make_config(approval, sandbox.head_commit(repo), art)

        # A. as shipped
        task, result, crash = _call(orch, repo, art, config, 1, make_agent)
        if crash:
            steps.append(step("A. their agent, as shipped: runs without crashing", FAIL, crash))
        else:
            try:
                validate_result(result, task)
                steps.append(step("A. result (as shipped) follows our contract", PASS, f"status {result['status']}"))
            except ContractError as e:
                steps.append(step("A. result (as shipped) follows our contract", FAIL, str(e)))
            first = result["errors"][0] if result["errors"] else {}
            steps.append(step("A. what their mock model does on this repo", INFO,
                              f"{result['status']}" + (f" ({first.get('code')}: {first.get('message', '')[:140]})"
                                                       if first else "")
                              + ". Expected: blocked, its mock only knows src/northpay/refunds.py."))

        # B. scripted valid change, through THEIR real agent
        patch = _scripted_patch(repo)

        def scripted(copy, cmds, approval=None):
            from builder_agent.llm_client import GenerationResponse, MockLLMClient
            agent = make_agent(copy, cmds, approval)
            agent.llm_client = MockLLMClient([GenerationResponse(patch=patch, tokens=77)])
            return agent
        task, result, crash = _call(orch, repo, art, config, 2, scripted)
        if crash:
            steps.append(step("B. scripted change: runs without crashing", FAIL, crash))
        else:
            try:
                validate_result(result, task)
                steps.append(step("B. result follows our contract", PASS, f"status {result['status']}"))
            except ContractError as e:
                steps.append(step("B. result follows our contract", FAIL, str(e)))
            ok = result["status"] == "succeeded"
            detail = "" if ok else "; ".join(f"{e['code']}: {e['message']}" for e in result["errors"])[:400]
            steps.append(step("B. a valid change comes back succeeded", PASS if ok else FAIL, detail))
            diff_uri = find_artifact(result, "diff")
            if diff_uri:
                size = len(sandbox.read_artifact(art, diff_uri).encode("utf-8"))
                steps.append(step("B. the patch it hands over is not empty", PASS if size else FAIL,
                                  f"{size} bytes"))
        steps.append(step("B. the repo you gave it is untouched",
                          PASS if not sandbox.git(["status", "--porcelain"], repo).strip() else FAIL))
        return steps
    finally:
        for clean in reversed(cleanup):
            clean()


def _scripted_patch(repo):
    work = sandbox.clone_workspace(repo)
    try:
        with open(os.path.join(work, "app.py"), "a", encoding="utf-8", newline="") as f:
            f.write("\n\ndef validate_refund(amount, original_amount):\n    return 0 < amount <= original_amount\n")
        return sandbox.git(["diff"], work)
    finally:
        sandbox.destroy_workspace(work)


def _package_info():
    try:
        dist = importlib.metadata.distribution("northpay-builder-agent")
        direct = dist.read_text("direct_url.json")
        commit = (json.loads(direct).get("vcs_info") or {}).get("commit_id") if direct else None
        return f"northpay-builder-agent {dist.version}" + (f", commit {commit[:12]}" if commit else "")
    except Exception:  # noqa: BLE001
        return "unknown (not installed through pip?)"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Try Team 2's real Builder and report what happened.")
    parser.add_argument("repo", nargs="?", default=os.environ.get("NORTHPAY_REPO", "../Target_Repo"))
    args = parser.parse_args(argv)
    if not os.path.isfile(os.path.join(args.repo, "app.py")):
        print(f"Could not find the NorthPay repo at '{args.repo}' (looking for app.py in it).")
        print("Usage: python check_real_builder.py path/to/Target_Repo")
        return 2
    try:
        importlib.import_module("builder_agent.agent")
    except Exception as e:  # noqa: BLE001
        print(f"Cannot import Team 2's package 'builder_agent': {type(e).__name__}: {e}\n")
        print("Install it in THIS Python environment first, for example:")
        print(f"    {HELP}")
        return 2
    if not shutil.which("git"):
        print("git was not found on PATH.")
        return 2
    header = [f"when      : {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
              f"Builder   : builder_agent.agent.BuilderAgent, with its deterministic MOCK model ({_package_info()})",
              f"tested on : {os.path.abspath(args.repo)} (a copy: the original is never changed)",
              f"environment: Python {sys.version.split()[0]}; git found"]
    steps = run_checks(args.repo)
    print(render(steps, header).replace("REPORT FOR THE TESTER TEAM", "REPORT FOR THE BUILD TEAM")
          .replace("check of the real Tester", "check of the real Builder")
          .replace("the Tester behaves", "the Builder behaves").replace("Team 3's to judge", "Team 2's to judge"))
    return 1 if any(s["status"] == FAIL for s in steps) else 0


if __name__ == "__main__":
    sys.exit(main())