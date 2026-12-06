# NorthPay orchestrator demo (Team 4)

A small manager that coordinates three FAKE agents (Planner, Builder, Tester)
working on a git copy of the NorthPay Sandbox API repo. Standard library only;
needs Python 3.11+ (to match Teams 1 and 2) and git.

## Run

    python run_demo.py path/to/Initial_Repo-main      # report card
    python -m unittest discover -s tests -t .          # this project's own tests

Optional: `NORTHPAY_INTERACTIVE=1` makes the human gates ask you on the keyboard.


## How a ticket flows

    check ticket -> Planner -> HUMAN GATE 1 (plan)
      -> approval is recorded and handed to the Builder in TRUSTED CONFIG (not the envelope)
      -> Builder: checks approval, edits a clone, runs the configured checks,
         returns a diff + an honest check report
      -> manager verifies: branch, allowed files, secrets, and the check report itself
      -> Tester on a clean clone with the diff applied (not committed)
      -> routed as in the table above (up to 3 Builder attempts, the most the contract allows)
      -> manager commits the diff, then the Tester's generated tests (only under tests/,
         same scope and secret checks as the Builder's diff), on feature/<ticket>, never main
      -> HUMAN GATE 2 (merge): shows the commit, the files, and the tests added

Trusted config (`orchestrator.make_config`) carries what the envelope may not:
the recorded approval, the check commands, the approved dependencies, and the base commit.
Agents are `run(task, repo_path, config)`.

## Contract rules we enforce 

- errors are `{code, message}` objects; a succeeded result has none, any other Builder result needs one
- a succeeded Builder result needs a branch, a full 40-character commit, a `diff` and a `check_report`
- artifacts are found BY TYPE, under `<artifacts_dir>/<run_id>/<task_id>/` (uris relative to artifacts_dir;
  a leading `artifacts/` is tolerated because Team 2's examples use it)
- `not_run` or `failed` checks never count as passing; metrics are never invented
  (fake agents report 0 tokens); the agent's own `seconds` is kept, our wall-clock goes in the audit log
- if no valid reply comes back, the manager writes the `failed` result itself
  (codes `agent_timeout`, `agent_protocol_error`, `agent_error`). Error codes are lowercase snake_case everywhere.
- a Builder or Tester question comes back as `needs_clarification`; the manager logs it and stops
  (re-running with human answers is not built yet)
- a succeeded Tester result needs `test_report` and `defect_list`, no critical/high defects;
  a failed result with defects must start with `defects_found`

## Contract freeze (Tester)

The Tester contract freezes at v1.0 at the end of Sprint 1; after that, changes need an RFC and an ADR on
both sides. What is frozen, what is not, and the freeze-day checklist are in `docs/contract-freeze.md`
(decision: `docs/adr/0001-freeze-tester-contract.md`; templates: `docs/rfc/`, `docs/adr/TEMPLATE.md`).

- Each agent has its own version in `contract.CONTRACT_VERSIONS`; results echo the version of their task.
- `tests/frozen/tester_contract.json` is the lock. `python -m tests.update_frozen_snapshot` regenerates it,
  and should be run only for the freeze itself or an approved RFC and ADR.
- Team 3's sample messages (`tests/fixtures/tester/`) are checked against our validators and `route_tester`.


## Files

    contract.py       message format (per-agent versions) + strict validation + frozen Tester surface
    agents/           planner.py, builder.py, tester.py (Teams 1-3 replace these)
    orchestrator.py   the manager: routing, retries, timeouts, validation, trusted config
    sandbox.py        tool gateway: git repo copy, clones, patches, run check commands
    guardrails.py     ticket check, branch + scope check, secret scan, check-report check
    human_gate.py     the two approval gates (who, when, why) -> returns the decision
    audit.py          append-only audit log
    run_demo.py       evaluation harness / report card
    tests/            contract, guardrail, agent, orchestrator, and frozen-contract tests
    tests/fixtures/tester/   Team 3's sample messages (drift detectors)
    tests/frozen/            the agreed Tester contract snapshot (the lock)
    docs/             contract-freeze.md, ADRs, RFC template

## Swapping in a real agent

Every agent is a function `run(task, repo_path, config)` that returns a result envelope.
In `orchestrator.py` change one line of `AGENTS`. For Team 2's Builder, write a small wrapper
that calls their code and converts the result. Teams 1 and 2 use different message shapes
today (see the comparison), so each real agent needs its own small adapter.

## Secrets

Team 1 reads `GEMINI_API_KEY` / `PLANNER_LLM`; Team 2 reads `LLM_MODE`, `LLM_API_KEY`,
`PRIMARY_MODEL`, `FALLBACK_MODEL`. Put keys in environment variables or a git-ignored `.env`.
Never write a key in code or commit it.