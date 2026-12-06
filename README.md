# Govern-Repo: NorthPay orchestration and governance (Team 4)

A small manager that coordinates three FAKE agents (Planner, Builder, Tester)
working on a git copy of the NorthPay Sandbox API repo. Standard library only;
needs Python 3.11+ (to match Teams 1 and 2) and git.

## Run

    python run_demo.py ../Target_Repo                 # report card (Target_Repo sits NEXT TO this folder)
    python -m unittest discover -s tests -t .          # this project's own tests

Optional: `NORTHPAY_INTERACTIVE=1` makes the human gates ask you on the keyboard.

## How the Tester's result is routed (TESTER_CONTRACT.md, section 5)

| Tester result | Manager does |
|---|---|
| `succeeded` | commit the Builder's diff, then the Tester's generated tests, then the merge gate |
| `failed` + first error code `defects_found` | the change has bugs: back to the Builder with the defects (`repair_context`) |
| `failed` + any other code (`budget_exceeded`, `commit_mismatch`, ...) | the Tester itself broke: stop the run |
| `needs_clarification` | a human has to look: stop, log `HUMAN_ATTENTION_NEEDED` with the questions |
| `blocked_by_guardrail` | a human has to look: stop, log `HUMAN_ATTENTION_NEEDED` with the blocker |

Neither of the last two ever retries the Builder. The run's outcome keeps the agent's own status, so the
evaluation report still counts guardrail catches separately. The same rule applies to the Planner and Builder.

Per-agent budgets live in `orchestrator.AGENT_BUDGETS` (Tester: 20,000 tokens / 120 s).
`artifacts_dir` is an absolute folder OUTSIDE the repo that outlives each run
(`NORTHPAY_ARTIFACTS_DIR`, default `run_artifacts/`); artifact uris are relative to it.
Each run also leaves `run_artifacts/<run_id>/final/final.diff` for the human reviewer.

## How a ticket flows

    check ticket -> Planner (through its ADAPTER) -> manager checks the plan -> HUMAN GATE 1 (the whole plan)
      -> approval is recorded and handed to the Builder in TRUSTED CONFIG (not the envelope)
      -> for EACH task in the Planner's builder_tasks, in order, each on top of the one before:
           Builder: checks approval, edits a clone, runs the configured checks,
              returns a diff + an honest check report
           manager verifies: branch, allowed files, secrets, and the check report itself
           Tester on a clean clone with the diff applied (not committed)
           routed as in the table above (up to 3 Builder attempts per task, the most the contract allows)
           manager commits the diff, then the Tester's generated tests (only under tests/,
              same scope and secret checks as the Builder's diff), on feature/<ticket>, never main
      -> HUMAN GATE 2 (merge), ONCE: shows every task's commit, the files, and the tests added

## The Planner: adapter, plan checks, and the task loop

Team 1 built the Planner to its own contract (a full `ticket`, type `plan_ticket`, `read_paths`,
errors that may be strings, extra metrics). The manager does NOT ask Team 1 to change anything.
`adapters/planner.py` translates our standard envelope into Team 1's native v0.1 envelope, and what they
send back into our standard result:

- we send the full ticket (the text stays data), the repo as a read-only path, and `max_iterations`
  squeezed into their 1-5 range; we never send fields their schema forbids (tested against THEIR schema file)
- their error codes become lowercase; a question or a guardrail block with no error text gets one written
- `llm_calls` is kept (Planner only); everything else they send is saved as a `native_result` artifact
- the Planner's `builder_tasks` (already in build order, already the Builder's `{id, title, acceptance}`)
  drive the loop. The manager refuses a bad plan BEFORE building anything: no tasks, more than
  `MAX_TASKS`, duplicate ids, a task that depends on one built later, or a task the Builder cannot accept
- the Planner's suggested `paths` are logged (`PLAN_PATHS_IGNORED`) and NEVER widen `allowed_paths`
- each task starts from the commit the previous task left, so the base commit moves forward
- a Planner question or guardrail block stops the run before any building and is flagged
  `HUMAN_ATTENTION_NEEDED`; `run_ticket(..., clarifications=[...])` re-asks with the human's answers

By default the fake Planner (`agents/planner.py`, native format) answers. To use Team 1's real program:

    NORTHPAY_PLANNER_COMMAND="python -m planner.cli" NORTHPAY_PLANNER_LLM=mock python run_demo.py <repo>

(This path is tested with a stand-in program only; try it with their real install and tell us what breaks.)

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


## Files (this is the structure the code needs: run every command from the repo root)

    README.md, AI_LOG.md, .gitignore
    contract.py       message format (per-agent versions) + strict validation + frozen Tester surface
    agents/           planner.py (speaks Team 1's native format), builder.py, tester.py (Teams 1-3 replace these)
    adapters/         planner.py: translates between our standard envelope and Team 1's
    fixtures/planner/ Team 1's recorded plans NP-101..NP-106 (demo data)
    orchestrator.py   the manager: routing, retries, timeouts, validation, trusted config
    sandbox.py        tool gateway: git repo copy, clones, patches, run check commands
    guardrails.py     ticket check, branch + scope check, secret scan, check-report check
    human_gate.py     the two approval gates (who, when, why) -> returns the decision
    audit.py          append-only audit log
    run_demo.py       evaluation harness / report card
    tests/            contract, guardrail, agent, orchestrator, and frozen-contract tests
    tests/fixtures/tester/   Team 3's sample messages (drift detectors)
    tests/fixtures/planner/  Team 1's schemas and sample message (our adapter is checked against them)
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