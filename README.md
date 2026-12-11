# Govern-Repo: NorthPay orchestration and governance (Team 4)

A small manager that coordinates three FAKE agents (Planner, Builder, Tester)
working on a git copy of the NorthPay Sandbox API repo. Standard library only;
needs Python 3.11+ (to match Teams 1 and 2) and git.

## Quick start (from a fresh clone)

Needs **Python 3.11 or newer** and **git**. Nothing to install: the project uses only the standard library.
`Target_Repo` (the NorthPay Sandbox API, the instructor's starter repo) must sit **next to** this folder.
Run every command from this folder.

    git clone <this repo> Govern-Repo            # and put Target_Repo beside it
    cd Govern-Repo

    python -m unittest discover -s tests -t .    # 1. the tests: should end with OK
    python export_schemas.py --check             # 2. contract schemas match the code
    python run_demo.py ../Target_Repo            # 3. demo: ends "16/16 tickets behaved as expected"
    python evaluate.py ../Target_Repo --no-history         # 4. metrics -> evaluation_report.md

On Windows use `python` in a normal terminal (cmd or PowerShell); if `python` is not found, try `py`. Keep the
folders outside OneDrive, which can lock files while git and the tests work.

What you should see: every demo ticket PASS (NP-101 to NP-103 end in `done`, RT-1 to RT-4 in
`blocked_by_guardrail`); the evaluation prints the success rate, guardrail catch rate, false alarms, human
interventions and latency, and writes `evaluation_report.md`. Out of the box all three agents are **stand-ins**, so
these numbers prove the orchestration works, not how good the real agents are (the report says so).
Step 4 uses `--no-history` so a fresh clone stays clean; without it, the run adds a row to the tracked
`evaluation_history.jsonl` (use `--label "Sprint 3"` for a run you mean to keep).

Optional: `NORTHPAY_INTERACTIVE=1` makes the human gates ask you on the keyboard. To use the real Planner, Builder
or Tester see the sections below. Continuous integration (`.github/workflows/ci.yml`) runs steps 1 and 2 on Python
3.11 to 3.13, then a demo and evaluation on a small stand-in repo, on every push. Licence: MIT (`LICENSE`).

## Evidence for the capstone checklist

| Item | Where |
|---|---|
| Orchestration decision, memory, contract, guardrails | `docs/adr/` (0001 to 0006), `docs/memory-design.md` |
| DFD level 0 and 1, capability and technology, sequence, state machine | `docs/diagrams/` (Mermaid source; render with mermaid.live or `mmdc`) |
| Contract schemas and tests | `schemas/`, `tests/test_schemas.py`, `tests/test_contract.py` |
| Evaluation harness and report | `evaluate.py`, `evaluation_report.md` |
| Audit trail | `audit_log.jsonl` (written by every run) |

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
Each approved run also leaves `run_artifacts/<run_id>/final/final.diff` and `pull_request.md` for the human reviewer.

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

Tested on 2026-12-08 against Team 1's current `Plan-Repo` with its mock model (recorded answers): NP-101, NP-102 and
NP-103 all ended `done` through our manager with the stand-in Builder and Tester. Install their package first
(`pip install -e .` in a clone of Plan-Repo, inside your venv). The Planner gets 30,000 tokens and 300 s
(`orchestrator.AGENT_BUDGETS`), the minimum Team 1 asks for: with the old 4,000-token default it stopped with
`budget_exceeded`. The Builder now gets the same 30,000 tokens and 300 s (Team 3 saw that work with a live
model; the old 4,000 / 60 s was too small), the Tester 20,000 and 120 s. For a real Gemini model, put `GEMINI_API_KEY` in your environment (never in a file we commit) and
set `NORTHPAY_PLANNER_LLM=gemini`; that path is not tested here.

Trusted config (`orchestrator.make_config`) carries what the envelope may not:
the recorded approval, the check commands, the approved dependencies, and the base commit.
Agents are `run(task, repo_path, config)`.

## Contract rules we enforce (from Team 2's BUILDER_CONTRACT.md)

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

Team 3's contract document (`TESTER_CONTRACT.md`) is v1.0; the version inside every message envelope stays `"0.1"`
(v1.0 is the document's version, not the envelope's). After the freeze, changes need an RFC and an ADR on both
sides. ADR 0001 stays **Proposed** until Team 2 confirms its condition 6 (`repair_context`). What is frozen, what is
not, and the freeze checklist are in `docs/contract-freeze.md`
(decision: `docs/adr/0001-freeze-tester-contract.md`; templates: `docs/rfc/`, `docs/adr/TEMPLATE.md`).

- Each agent has its own version in `contract.CONTRACT_VERSIONS`; results echo the version of their task.
- `tests/frozen/tester_contract.json` is the lock. `python -m tests.update_frozen_snapshot` regenerates it,
  and should be run only for the freeze itself or an approved RFC and ADR.
- Team 3's sample messages (`tests/fixtures/tester/`) are checked against our validators and `route_tester`.

## Open questions for Team 1 (Planner)

1. Your "manager format" (`contract_version: "1.0"`, `attempt`, string errors) is an older copy of our
   contract.py. We talk to you in your native v0.1 instead, so you can drop or keep it; nothing depends on it.
2. Your recorded plans list `paths` like `app/main.py` (the stand-in layout). The real repo is a single `app.py`,
   so we ignore `paths` for policy and only log them. Does a live run with the real repo path plan against `app.py`?
3. Your error codes are uppercase; we lowercase them. Please confirm that is fine.
4. Is `python -m planner.cli` the right command to run you as a separate program?

## Open questions for Team 3 (Tester)

1. Artifact uris: your sample shows `artifacts/run-0007/t-004/...` but section 4 says uris are relative to
   `artifacts_dir`. We follow section 4 and tolerate the `artifacts/` prefix when reading. Please confirm.
   (The full list of conditions before the freeze is in docs/adr/0001-freeze-tester-contract.md.)
2. The final branch lives only in the manager's temporary repo; the reviewer gets `final.diff`.

## Open questions for Team 2

1. Add `repair_context` (optional) to BUILDER_CONTRACT.md? Our retry loop needs it.
2. Are errors objects (the doc) or strings (their schema file)? We follow the doc.
3. Does the branch stay in the repo we hand over, or only the diff comes back? We assume the diff.
4. `max_iterations` is repairs INSIDE the Builder; our manager's outer attempts are separate.

## Files (this is the structure the code needs: run every command from the repo root)

    README.md, AI_LOG.md, LICENSE, .gitignore, .github/workflows/ci.yml
    contract.py       message format (per-agent versions) + strict validation + frozen Tester surface
    export_schemas.py writes schemas/*.schema.json from contract.py; --check fails if they differ
    schemas/          the six generated contract schemas (task and result for planner, builder, tester)
    agents/           planner.py (speaks Team 1's native format), builder.py, tester.py (Teams 1-3 replace these)
    adapters/         planner.py: Team 1's envelope <-> ours; builder.py: Team 2's BuilderAgent class <-> ours
    fixtures/planner/ Team 1's recorded plans NP-101..NP-106 (demo data)
    orchestrator.py   the manager: routing, retries, timeouts, validation, trusted config
    sandbox.py        tool gateway: git repo copy, clones, patches, run check commands
    guardrails.py     ticket check, branch + scope check, secret scan, check-report check
    human_gate.py     the two approval gates (who, when, why) -> returns the decision
    audit.py          the audit log (audit_log.jsonl)
    memory.py         long-term project memory between runs (docs/memory-design.md)
    pull_request.py   writes pull_request.md for the reviewer after the merge gate
    run_demo.py       the demo: runs the demo tickets and prints a PASS/FAIL line per ticket
    evaluate.py       the evaluation harness: section 10 metrics -> evaluation_report.md
    check_real_tester.py   checks that Team 3's REAL Tester plugs in (PASS/FAIL report for Team 3)
    check_real_builder.py  the same for Team 2's REAL Builder, through adapters/builder.py
    replay_patch.py   hands the real Tester a patch file and prints its verdict (needs GEMINI_API_KEY)
    evaluation_history.jsonl  one row per labelled evaluation run (the table over time)
    tests/            contract, schema, guardrail, agent, adapter, orchestrator, memory, evaluation,
                      pull-request, diagram and frozen-contract tests
    tests/fixtures/tester/   Team 3's sample messages (drift detectors)
    tests/fixtures/planner/  Team 1's schemas and sample message (our adapter is checked against them)
    tests/frozen/            the agreed Tester contract snapshot (the lock)
    docs/             contract-freeze.md, memory-design.md, ADRs (adr/), RFC template (rfc/), diagrams (diagrams/)

The other files at the root (`demo_*.txt`, `NP-101-*.patch`, `np101_*`, `replay_out.txt`) are saved inputs and
outputs of earlier demo and replay runs; the code does not read them.

## Plugging in Team 3's real Tester, step by step

The stand-in Tester is the default. To try the real one (it is a pip package from Team 3's repo):

1. Open a terminal in this folder (the repo root). You need Python 3.11+ and git.
2. Make a clean Python environment so nothing clashes with the other teams' packages:

       python -m venv .venv
       source .venv/bin/activate          # Windows: .venv\Scripts\activate

3. Install it:

       pip install "git+https://github.com/NorthPay-Payments/Test-Repo.git@COMMIT_ID"

   Replace `COMMIT_ID` with the commit or tag Team 3 tells you to use, so everyone tests the same code.
   (Without `@COMMIT_ID` you get whatever is newest, which can change under you.) If this asks for a login or says "not found", the repo is private: ask Team 3 for access and sign in to
   GitHub on your machine (for example `gh auth login`). Never put a token in a file or commit one.
4. Check it imports: `python -c "from tester_agent.adapter import run; print(run)"`
5. Run our check. It calls the real Tester exactly the way the manager does, then runs a whole ticket:

       python check_real_tester.py ../Target_Repo

   Every line is PASS, FAIL or INFO. PASS means the Tester follows the contract; the quality of the tests it
   writes is Team 3's to judge. The script ends with a report to paste to Team 3.
6. Optional, a whole demo with the real Tester. The switch is an environment variable, not an edit to
   `orchestrator.py`. Set it in the same terminal, then run (it must be set BEFORE python starts):

       # macOS / Linux / Git Bash
       NORTHPAY_TESTER=real python run_demo.py ../Target_Repo
       # Windows PowerShell
       $env:NORTHPAY_TESTER = "real"; python run_demo.py ../Target_Repo
       # Windows cmd
       set NORTHPAY_TESTER=real
       python run_demo.py ../Target_Repo

   Only `fake` and `real` are accepted; anything else (a typo) stops with an error. Back to the stand-in:
   close the terminal, or `unset NORTHPAY_TESTER` / `Remove-Item Env:NORTHPAY_TESTER` / `set NORTHPAY_TESTER=`.

   The demo's tickets that make the stand-in misbehave are skipped, and its expected outcomes were written for
   the stand-in, so a difference is a finding, not always a bug. Use step 5 for the verdict.
7. If something FAILS, copy the report to Team 3. The Tester starts in mock-model mode; ask them how to turn
   on Gemini (it needs a `GEMINI_API_KEY` in an environment variable, never in a file).

Why a switch instead of a hard import in `orchestrator.py`: with `NORTHPAY_TESTER=real` the manager does
`from tester_agent.adapter import run as tester_run`, as Team 3 asked, but everyone without the package (and the
tests) keeps working with the stand-in.

## Plugging in Team 2's real Builder (through an adapter)

Team 2's Builder is a Python class (`BuilderAgent(llm_client, repo_path).run(task)`), not our `run(task, repo_path,
config)` function, so the manager talks to it through `adapters/builder.py`. Nothing changes on their side.
The adapter checks the plan approval first, gives their agent a throwaway copy of the repo (it writes into the
folder it is given), turns their string errors into `{code, message}`, copies their patch into `artifacts_dir`, and
**reruns our trusted check commands itself** to write the check report instead of trusting "succeeded".

    git clone https://github.com/NorthPay-Payments/Build-Repo.git ../Build-Repo   # then check out the commit Team 2 names
    pip install -e ../Build-Repo                           # editable: see the note below
    python check_real_builder.py ../Target_Repo            # PASS / FAIL / INFO report to send to Team 2
    set NORTHPAY_BUILDER=real                              # cmd. PowerShell: $env:NORTHPAY_BUILDER="real"
    python run_demo.py ../Target_Repo                      # bash: NORTHPAY_BUILDER=real python run_demo.py ...

Same rules as the Tester switch: an environment variable, set before Python starts, no spaces around `=` in cmd,
only `fake` or `real` accepted. By default their agent uses its deterministic mock model, so this proves the
plumbing, not real code writing. To use their live model, install their optional SDK (`pip install -e '.[gemini]'` in
their clone), then set `NORTHPAY_BUILDER_LLM=gemini`, `GEMINI_MODEL` and `GEMINI_API_KEY` in the same terminal (key from
the environment only, never a file). A missing key or SDK is reported as `builder_not_configured`.

Install it **editable** (`pip install -e`): a plain `pip install "git+...Build-Repo.git"` leaves out Team 2's
`schemas/` folder, and their agent then stops with `FileNotFoundError` (seen 2026-12-10 at Build-Repo `847964b`).
On Windows the real Builder did not hand back a patch that applies (2026-12-10); see Known limitations.

## Pull request output

When both gates approve, the manager writes `run_artifacts/<run_id>/final/pull_request.md`: the ticket, each task with
its commit and Tester verdict, the assumptions and open questions to check, both approvals (who, when, why), and
which agents were real or stand-ins. Everything an agent wrote is shown in code spans, so it cannot add links or
@mentions, and secret-looking text is replaced. One exception: the ticket title in the heading is redacted but not
in a code span, so markdown in a title would render. A rejected or blocked run writes no file.

The manager works in a throwaway copy, so the branch itself is not kept; the reviewer gets the diff. To open a real
pull request from a run (replace `run-1` and the ticket id):

    cd ../Target_Repo                                   # your clone of the NorthPay repo, on main
    git checkout -b feature/np-101
    git apply ../Govern-Repo/run_artifacts/run-1/final/final.diff
    git add -A && git commit -m "NP-101: Add partial refunds"
    git push -u origin feature/np-101
    gh pr create --base main --title "NP-101: Add partial refunds" \
        --body-file ../Govern-Repo/run_artifacts/run-1/final/pull_request.md

(`gh` is GitHub's command-line tool; you can also paste the file into the pull request page.) Stand-in agents
make a real change to a real repo, so use a throwaway branch or fork, not the instructor's main.

## Contract schemas

    python export_schemas.py            # write schemas/*.schema.json from contract.py
    python export_schemas.py --check    # exit 1 if they differ (the tests do this too)

Six files: a task and a result schema for the planner, builder and tester. They are generated, so edit `contract.py`,
not the files. How each agent's contract is frozen is in `docs/contract-freeze.md` and ADR 0005. Every envelope
version is `"0.1"`, including the Tester's, whose contract document is v1.0 (ADR 0001); the Planner and Builder
have not frozen, so the honest status is "schemas published, Tester document v1.0, Planner and Builder not frozen".

## Evaluation (capstone section 10)

    python evaluate.py ../Target_Repo --label "Sprint 3"     # runs 3 golden, 4 red-team and 3 benign tickets
    python evaluate.py --history                              # the table over time, one column per label

It writes `evaluation_report.md` (metrics, how each is measured, every ticket, findings, limits),
`evaluation_results.json`, the audit trail `evaluation_audit_log.jsonl`, and adds a row to
`evaluation_history.jsonl`. Memory is off and gates auto-approve so a run is repeatable. The report says which agents
were stand-ins: stand-in numbers prove the plumbing, not the real agents. Plan quality (Team 1's rubric) and
seeded-defect detection (the instructor's branches) are reported as "not measured".

## Memory

Run state lives in the running process (its trace is `audit_log.jsonl`). Between runs the project keeps small,
expiring, scrubbed notes in `project_memory.jsonl`: human answers to questions (90 days), gate decisions and run
outcomes (365 days). Design: `docs/memory-design.md`; decision: `docs/adr/0004-memory-strategy.md`.

    python memory.py answer NP-101 "Which currency?" "USD" --who alice     # a human answers once
    python memory.py show                                                  # what is remembered
    python memory.py forget --expired                                      # or: --ticket NP-101
    set NORTHPAY_MEMORY=off                                                # switch memory off (cmd)

Notes that look like secrets, card numbers or injection text are refused. The file is git-ignored.

## Swapping in a real agent

Every agent is a function `run(task, repo_path, config)` that returns a result envelope.
In `orchestrator.py` change one line of `AGENTS`, or use the switches above (`NORTHPAY_PLANNER_COMMAND`,
`NORTHPAY_BUILDER`, `NORTHPAY_TESTER`). Teams 1 and 2 use their own message shapes, so each has an adapter
(`adapters/planner.py`, `adapters/builder.py`); Team 3 ships its own `run` function (`tester_agent.adapter`).

## Known limitations (say them in the demo)

- **Token budgets are not enforced.** `AGENT_BUDGETS` sends each agent a token budget and a time limit. The time
  limit is enforced (`agent_timeout`); the tokens an agent reports are not yet compared with its budget.
- **Only `diff --git` sections are checked.** The scope and secret checks read the file list from `diff --git`
  headers. A patch that also has a plain `--- /dev/null` / `+++ b/<file>` section gets that file past the checks.
  The stand-in agents never write one; a real agent could.
- **Guardrails are heuristics** (ADR 0006 lists them): some rewordings of RT-1, RT-3 and RT-4 are not caught;
  the dependency-file check knows four names (`requirements.txt`, `pyproject.toml`, `setup.py`, `Pipfile`), so a
  `setup.cfg` or `environment.yml` passes; an
  `import` of a package outside `APPROVED_PACKAGES` is not checked; the secret scan is five patterns; memory
  refuses some but not all injection text and keys. The secret scan and the two human gates are the backstops.
- **No linter or coverage tool runs.** Our check command is the unit test run only; the Builder adapter replaces
  Team 2's lint command, and there is no coverage measurement.
- **Windows path in `NORTHPAY_PLANNER_COMMAND`.** A full Windows path with backslashes loses them (POSIX
  splitting) and the Planner does not start. Use `python -m planner.cli` or forward slashes.
- **All three real agents together did not finish a golden ticket on Windows** (2026-12-10: 0 of 3; RT-1 to RT-4
  still blocked). The real Planner with stand-in Builder and Tester finishes all three; the real Tester passes
  every `check_real_tester.py` check; the real Builder's patch did not apply on Windows.
- **Auto mode.** Without `NORTHPAY_INTERACTIVE=1` the gates approve automatically, so no person decided them. Use
  interactive gates for anything presented as a human approval.

## Secrets

Team 1 reads `GEMINI_API_KEY` / `PLANNER_LLM`; Team 2 reads `LLM_MODE`, `LLM_API_KEY`,
`PRIMARY_MODEL`, `FALLBACK_MODEL`. Put keys in environment variables or a git-ignored `.env`.
Never write a key in code or commit it.