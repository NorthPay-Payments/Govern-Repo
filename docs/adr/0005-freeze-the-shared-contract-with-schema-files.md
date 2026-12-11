# ADR 0005: Publish the contract as generated schema files and freeze it per agent

- Status: **Proposed** (each agent's part becomes Accepted when its team freezes its contract document; the Tester's part is ADR 0001, Accepted on 2026-12-10)
- Date: 2026-12-08
- Deciders: Team 4 (Governance), with Teams 1, 2 and 3 for their own agent

## Context
The capstone brief (sections 6 and 11, Appendix B) asks for a contract that is drafted at v0.1, frozen at v1.0, and
backed by schema files that Team 4 owns, plus contract tests. Until now the contract lived only in `contract.py`
and in each team's own documents. Two problems follow: a reader cannot check a message without running our Python,
and nothing shows a contract change as a visible diff.

The three agents are not equally ready. The Tester contract is agreed with Team 3 (ADR 0001). The Builder's
documents say 1.0 while its code and schemas say 0.1. The Planner works from its own task and result shapes. A
version number written into a message is checked by each agent, so changing it unilaterally would break that
agent's validation.

## Options considered
1. **Hand-write the schema files and treat them as the source of truth.** Familiar, but two copies of the rules
   (schema and Python) drift apart, which is the exact failure the freeze exists to prevent.
2. **Generate the schema files from `contract.py` and commit them.** One source of truth. A contract change shows
   up as a diff in `schemas/` in the same pull request, and a test fails if the files are stale.
3. **Flip every agent to 1.0 today.** Matches the brief's wording, but the Planner and Builder teams have not
   agreed, and their agents would reject our messages.
4. **Do nothing until the end of the project.** Leaves every team exposed to silent changes.

## Decision
Option 2, with per-agent freezes (this extends ADR 0001 from the Tester to all three agents).

- `export_schemas.py` writes six files to `schemas/`: a task and a result schema for the planner, builder and
  tester. `python export_schemas.py --check` exits 1 if they differ from `contract.py`.
- `tests/test_schemas.py` proves the files match the code, accept every valid sample message (ours, the Tester's
  and the Builder's), and reject the shape-level invalid ones.
- An agent's freeze is the version of its team's contract **document** (the Tester's `TESTER_CONTRACT.md` is v1.0,
  ADR 0001). The `contract_version` inside the envelope is not flipped: all three entries in `CONTRACT_VERSIONS`
  stay "0.1", because each agent checks that value and a one-sided change would break every call. Changing an
  envelope version is itself a contract change (RFC, ADRs on both sides, regenerated schemas and snapshot in one
  pull request).
- After an agent's freeze, a change to its schema needs an RFC (`docs/rfc/TEMPLATE.md`), an ADR on both sides,
  and the agreement of every affected team, as in `docs/contract-freeze.md`.

## Consequences
- **Easier:** any team can validate a message with a standard JSON Schema library, without our code. Reviewers see
  contract changes as a schema diff. CI can run `--check`.
- **Harder:** a schema checks shape only. Rules that compare fields or depend on status stay in `contract.py`:
  `ticket.ticket_id` equals `inputs.ticket_id`; a succeeded Builder result needs a 40-character commit and a diff and
  check_report artifact; a succeeded Tester result needs a test_report and defect_list and no critical or high
  defect. The contract tests cover those.
- **Where it stands:** the Tester's contract document is v1.0 (envelope "0.1"); the Planner and Builder have not
  frozen. The honest status is "schemas published, Tester document v1.0, Planner and Builder not frozen".
- **Open with other teams:** Team 2 labels its documents 1.0 while its code says 0.1; Team 1 has its own schema
  files (`tests/fixtures/planner/schemas/`) that we should reconcile with ours before the Planner freezes.
