"""Hand the REAL Tester a patch someone else wrote, and print its verdict. Nothing is built by a Builder.

    python replay_patch.py ../Target_Repo correct.patch seeded.patch

For each patch file: clean clone of main, patch applied (not committed), one call to the real Tester with the
same trusted config the manager uses, then the status, the defects (file:line and text), and the tokens.
Needs the Tester installed and GEMINI_API_KEY in the environment (it is never printed or written).
It works on copies; your Target_Repo and audit log are not touched.
"""
import importlib
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone

import sandbox
from check_real_tester import REF, _call, _orchestrator
from contract import make_task

# The ticket sentence from the capstone PDF (the same text evaluate.py uses). Nothing is added to it.
SPEC = {"id": "NP-101", "title": "Add partial refunds",
        "acceptance": ["A refund may not exceed the captured amount minus earlier refunds."]}


def replay(orch, tester_run, repo_src, patch_path, seconds=300):
    with open(patch_path, "rb") as f:
        patch = f.read().decode("utf-8")
    artifacts = tempfile.mkdtemp(prefix="replay_artifacts_")
    repo = sandbox.prepare_repo(repo_src)
    workspace = sandbox.clone_workspace(repo)
    try:
        sandbox.apply_patch(workspace, patch)
        approval = {"gate": "PLAN_APPROVAL", "run_id": "run-1", "approved": True, "approved_by": "replay_patch",
                    "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "why": "replay"}
        config = orch.make_config(approval, sandbox.head_commit(repo), artifacts)
        budget = {**orch.AGENT_BUDGETS["tester"], "max_seconds": seconds}
        task = make_task("run-1", "t-2", "tester", "NP-101", SPEC, REF, orch.CONSTRAINTS, budget)
        kind, value, elapsed = _call(tester_run, (task, workspace, config), seconds)
        return kind, value, elapsed
    finally:
        sandbox.destroy_workspace(workspace)
        sandbox.destroy_workspace(repo)
        shutil.rmtree(artifacts, ignore_errors=True)


def show(name, kind, value, elapsed):
    print(f"\n=== {name} ===")
    if kind != "ok":
        print(f"Tester did not answer normally: {kind}: {value}")
        return
    print(f"status: {value['status']}   ({elapsed:.1f}s, {value['metrics'].get('tokens')} tokens)")
    for e in value["errors"]:
        print(f"  error {e['code']}: {e['message'][:300]}")
    for d in (value.get("outputs") or {}).get("defects", []):
        print(f"  defect [{d.get('severity')}] {d.get('file', '')}:{d.get('line', '')} {d.get('description', '')[:300]}")


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    if not os.environ.get("GEMINI_API_KEY"):
        print("GEMINI_API_KEY is not set in this shell, so the Tester cannot call the model. Set it first.")
        return 2
    orch = _orchestrator()
    tester_run = importlib.import_module("tester_agent.adapter").run
    for path in argv[2:]:
        if not os.path.isfile(path):
            print(f"No such patch file: {path}")
            return 2
        show(os.path.basename(path), *replay(orch, tester_run, argv[1], path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
