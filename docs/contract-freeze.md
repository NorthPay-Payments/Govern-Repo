# Contract freeze: how the Tester contract is locked (Team 4 side)

Status: **ADR 0001 Accepted on 2026-12-10 (Team 3 and Team 2 both confirmed). Team 3 tags v1.0.0 next.** The Builder and Planner parts are not frozen.
See ADR 0001 for the decision and the conditions that must be settled first.

## What "frozen" means

A freeze does not mean "never changes". It means **no casual changes**. After v1.0, anyone who wants to
change the frozen Tester contract must:

1. write a short **RFC** (`docs/rfc/TEMPLATE.md`): what changes, why, who is affected;
2. record an **ADR** on both sides (Team 3 and Team 4): the decision, with the alternatives;
3. get the agreement of **every affected team**; and
4. update `tests/frozen/tester_contract.json` in the **same pull request**, linking the RFC and ADR.

## What is frozen (it is exactly what the snapshot lists)

The Tester's task and result message shapes: field names, the four statuses, `outputs` (`tests_run`,
`defects`, `summary`), the defect shape, severities, artifact types, the `type` value (`verify_change`),
the `defects_found` code that triggers a Builder retry, and the per-agent version.

Two things are shared, so changing them needs more than Teams 3 and 4:

- **The defect shape** is also the Builder's `repair_context`: Team 2 must be in the RFC.
- **The common skeleton** (run and task IDs, statuses, `{code, message}` errors, `artifacts`, `metrics`)
  is used by every agent: every team must be in the RFC.

## What is NOT frozen (change freely, no RFC)

Budgets (tokens, seconds), the coverage threshold, check commands, flaky re-runs, mutation settings,
the approved-package list, and bug fixes that do not change the message format.

## How the lock works

- `contract.tester_contract_surface()` describes the frozen parts as plain data.
- `tests/frozen/tester_contract.json` is the agreed copy. `tests/test_tester_contract_frozen.py` fails if they differ.
- Team 3's own sample messages live in `tests/fixtures/tester/`. Our validators and routing are tested against
  them, so drift on either side shows up as a failing test.
- Routing of the Tester's result is one pure function, `orchestrator.route_tester`, tested on those samples.

## Freeze day checklist (same day, both repos)

1. **"1.0" is the version of the contract document only.** The `contract_version` inside every envelope stays `"0.1"`
   (agreed with Team 3 on 2026-12-10), so `CONTRACT_VERSIONS["tester"]` does not change and no agent breaks on freeze day.
   Team 3 tags its repo `v1.0.0` once ADR 0001 is Accepted.
2. Run `python -m tests.update_frozen_snapshot` only if the frozen surface changed, and commit the snapshot with it.
3. Run the whole suite, including `python run_demo.py`, and Team 3's contract tests against `adapter.run`.
4. Tag both repos (for example `contract-tester-v1.0`) and announce it in the Scrum of Scrums.

The Planner and Builder keep their own versions (`0.1`) until their teams freeze.

## Error codes

Our contract does not list error codes. Only `defects_found` is special (a `failed` Tester result that starts with it
goes back to the Builder). Every `blocked_by_guardrail` or `needs_clarification` result goes to a human, whatever its
code. New codes are therefore additive and need no change on our side. Agreed so far for the Tester:
`artifacts_dir_invalid`, `defects_found`, and, from 2026-12-10, `unapproved_dependency` (`blocked_by_guardrail`: the
Builder's change adds or imports a package that is not on the approved list).

## Schema files (all three agents)

`schemas/` holds a task and a result JSON Schema per agent. They are generated from `contract.py` by
`export_schemas.py`, so they cannot drift from the code. `python export_schemas.py --check` (also run by the tests)
fails if they are stale. After an agent's freeze, a diff in its schema files is exactly the change that needs an RFC
and an ADR. A schema checks shape only; rules across fields stay in `contract.py`. See ADR 0005.