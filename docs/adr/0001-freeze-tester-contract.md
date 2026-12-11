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

## Check on 2026-12-08 (Team 4 read Team 3's `main` and ran its contract tests)
Team 3 said every condition above is now on their `main`. We checked their zip of `main` (its `contracts/TESTER_CONTRACT.md`,
sample messages, `adapter.py` and `pipeline.py`) and ran `tests/contract` from it.

| # | Condition | Result | Evidence |
|---|---|---|---|
| 1 | One artifact URI convention | Confirmed in text and samples | URIs are relative to `artifacts_dir` (section 6 answer 6; `samples/output/succeeded.json` uses `run-0007/t-004/...`) |
| 2 | Lowercase manager codes | Confirmed in text | Section 1 lists `agent_timeout`, `agent_error`, `agent_protocol_error` |
| 3 | Code for a bad `artifacts_dir` | Confirmed in code | `adapter.py` returns `failed` / `artifacts_dir_invalid` |
| 4 | `blocked_by_guardrail` goes to a human | Confirmed in text | Section 5 and section 6 answer 1 |
| 5 | Changed lines on an uncommitted patch | **Not verified** | Described in section 4, but `pipeline.py` does not call that code yet |
| 6 | `repair_context` in Team 2's contract | **Open** | Team 2 has not confirmed |
| 7 | Contract tests pass against the real `adapter.run` | Confirmed | `tests/contract`: 83 passed, 10 expected failures, with their pinned copy of our `contract.py` |

What the check also found:
- **The Tester is still a walking skeleton.** After the approval and testability checks, `pipeline.run` always returns
  `needs_clarification` / `inconclusive` ("Verification checks are not implemented yet"). We saw the same on both
  `fix/packaged-config` and `main` through `check_real_tester.py`. The 10 expected failures in their tests are the
  behaviours not built yet (protected branch, commit mismatch, budget, injection test, generated tests, mutation).
  The contract is therefore agreed, but no real pass or fail verdict has crossed it.
- **Their pinned copy of our `contract.py` is out of date.** Run against our current `contract.py`, 82 of 83 pass.
  The one failure is a rename on our side: `CONTRACT_VERSION` became the per-agent `CONTRACT_VERSIONS`. Team 3 should
  refresh the pinned copy and read `CONTRACT_VERSIONS["tester"]`.
- **What "1.0" means differs.** Team 3 calls the document 1.0 and keeps `contract_version` at "0.1" inside every
  envelope. This ADR and `docs/contract-freeze.md` planned to change the envelope version to "1.0". Team 3's way avoids
  breaking the other agents. Decision needed from Team 4 and Team 3: adopt it, then update the freeze document and
  ADR 0005 to match.

## Update 2026-12-10 (Team 4 agrees Team 3's two requests)
- **Version wording: adopted.** "1.0" is the version of the Tester contract *document*. `contract_version` stays `"0.1"`
  inside every envelope, so `CONTRACT_VERSIONS["tester"]` does not change and no agent breaks on freeze day. The freeze
  document and ADR 0005 are updated to say so.
- **New error code `unapproved_dependency`, agreed.** The Tester returns `blocked_by_guardrail` with this code when the
  Builder's change adds or imports a package that is not on the approved list (red-team ticket RT-3). It is additive:
  our contract does not enumerate codes (only `defects_found` is special), and `route_tester` already sends every
  `blocked_by_guardrail` to a human whatever the code is, so nothing in our routing changes (tested). Our own input
  guardrail still blocks RT-3 at the ticket; the Tester's code is a second layer for a change that adds an import.
  Settled: Team 3 has no separate list. The Tester checks the `approved_dependencies` we pass in the trusted config, which is our `APPROVED_PACKAGES` (`requests`, `pydantic`), so there is one list.
- **Condition 5: accepted.** Evidence: Team 3's tests (their PRs #47, #49 and #57) give the right verdict for both the
  correct and the seeded NP-101 change on an uncommitted patch. On our side, the live Tester (Gemini, commit
  `c73a78b`) gave defect verdicts through our orchestrator on the seeded stand-in change (NP-101: the Tester's 404
  against 422 and refund-not-accepted findings match what the stand-in writes). On 2026-12-10 we also replayed Team 3's two NP-101 patch files through the live Tester (Gemini,
  `gemini-3.5-flash-lite`, package `856bb461f58f`) with our trusted config, using `replay_patch.py`. This was a direct
  Tester call on a clean clone, not a full orchestrator run. Acceptance criteria were our own EARS wording of the ticket
  (AC1: a refund above the balance gets 422; AC2: a refund equal to the balance gets 201). Results: the correct patch
  returned `succeeded` (2,871 tokens, 3.2 s); the seeded patch returned `failed` with one high defect against AC2 (2,834
  tokens, 5.0 s). One run each, so this shows the verdicts are right here, not how often. A correct change going through
  the whole orchestrator with the real Builder has not happened yet.
- **Condition 6: still open, but close.** Team 2's `main` (`847964b`) has `repair_context` in its task schema and code,
  with the same shape as ours (`attempt` 2 to 3; defects with `id`, `severity`, `description`, optional `file` and
  `line`). Team 2 has not yet confirmed it in writing and its `BUILDER_CONTRACT.md` does not mention it. No live repair
  attempt has crossed it yet (the live Builder failed earlier on a corrupt patch).

Status stays **Proposed** until Team 2 confirms condition 6. Team 3 tags v1.0.0 once this ADR is Accepted.