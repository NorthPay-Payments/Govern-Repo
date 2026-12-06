# ADR 0001: Freeze the Tester contract at v1.0 at the end of Sprint 1

- Status: **Proposed** (becomes Accepted on freeze day, once the conditions below are settled)
- Date: 2026-12-05
- Deciders: Team 3 (Tester) and Team 4 (Governance)

## Context
Team 3 wrote `TESTER_CONTRACT.md` to match our `contract.py` and `orchestrator.py`, and asked to freeze it as
v1.0 at the end of Sprint 1, with later changes only through an RFC and an ADR on both sides. This is the rule
the assignment already sets for the shared schemas.

## Options considered
1. **Freeze only the Tester contract now; keep the Planner and Builder at 0.1.** Matches how the teams are
   actually progressing. Needs a per-agent version in our code.
2. **Freeze everything together.** Simplest to explain, but the Planner and Builder contracts are not agreed yet.
3. **No freeze until the end of the project.** Leaves every team exposed to silent changes.

## Decision
Option 1. `CONTRACT_VERSIONS` holds one version per agent. The frozen parts are listed by
`tester_contract_surface()` and locked by `tests/frozen/tester_contract.json`. Budgets, thresholds and check
commands stay in config and are not frozen. Details: `docs/contract-freeze.md`.

## Consequences
- Changing the Tester contract after freeze day needs an RFC and an ADR on both sides, in one pull request
  with the snapshot update. Defect-shape changes also need Team 2; skeleton changes need every team.
- The version bump must happen on the same day in both repos.
- We carry per-agent versions until the Planner and Builder freeze too.

## Conditions to settle before freeze day
| # | Condition | Our side | Waiting on |
|---|---|---|---|
| 1 | One artifact URI convention (their sample shows `artifacts/...`, their text says relative to `artifacts_dir`) | We read both | Team 3 picks one |
| 2 | Manager codes in their section 1 are lowercase (`agent_timeout`, `agent_error`, `agent_protocol_error`) | Done | Team 3 updates the text |
| 3 | A code for a bad `artifacts_dir` (we use `artifacts_dir_invalid`) | Done | Team 3 agrees the name |
| 4 | `blocked_by_guardrail` goes to a human like `needs_clarification` and never retries the Builder | Done | Team 3 adds it to section 5 |
| 5 | Changed-line detection works on an uncommitted patch on top of `main` (our hand-off) | n/a | Team 3 answers |
| 6 | The Builder's `repair_context` field is in Team 2's contract | We send it | Team 2 confirms |
| 7 | Team 3's contract tests pass against the real `adapter.run` | n/a | Team 3 |
