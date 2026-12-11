# Contract freeze: how the Tester contract is locked (Team 4 side)

Status: **agreed with Team 3.** Team 3's contract document (`TESTER_CONTRACT.md`) is v1.0. "v1.0" is the
version of the document; the `contract_version` inside every envelope stays `"0.1"`. ADR 0001 records the decision
and stays Proposed until its last condition (Team 2 confirms `repair_context`) is settled.

## What "frozen" means

A freeze does not mean "never changes". It means **no casual changes**. After the v1.0 document, anyone who wants to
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

1. No envelope version change: `CONTRACT_VERSIONS["tester"]` stays `"0.1"` in `contract.py`, and Team 3 keeps
   `"0.1"` in its supported versions. (Changing it on one side only would make every Tester call fail with
   `unsupported_version`; a change would need an RFC and an ADR on both sides.)
2. Run `python -m tests.update_frozen_snapshot` and confirm the snapshot did not change; if it did, the change needs
   an RFC first.
3. Run the whole suite, including `python run_demo.py`, and Team 3's contract tests against `adapter.run`.
4. Tag both repos (for example `contract-tester-v1.0`) and announce it in the Scrum of Scrums.

The Planner and Builder keep their own versions (`0.1`) until their teams freeze.

## Schema files (all three agents)

`schemas/` holds a task and a result JSON Schema per agent. They are generated from `contract.py` by
`export_schemas.py`, so they cannot drift from the code. `python export_schemas.py --check` (also run by the tests)
fails if they are stale. After an agent's freeze, a diff in its schema files is exactly the change that needs an RFC
and an ADR. A schema checks shape only; rules across fields stay in `contract.py`. See ADR 0005.