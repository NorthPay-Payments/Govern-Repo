# Resume pack: Team 4, Orchestration and Governance

Every number below was measured on `main` `c2f1221` (Dec 11, 2026, Windows, Python 3.11) or is read from a file in the repository; the evidence column says where. The course rule: "Resume pack: project title, description, and bullets, backed by evidence in the repository." Only claim what is measured.

## Project title
**NorthPay multi-agent SDLC: orchestration and governance layer**

## One-paragraph description
A supervisor that turns a payments-company ticket into a reviewed pull request by coordinating three AI agents built by three other teams: a Planner, a Builder and a Tester. It talks to every agent only through a versioned JSON contract, works in a sandbox copy of the repository, checks every patch with deterministic guardrails, and stops twice for a recorded human decision (plan approval and merge approval). Every step is written to an append-only audit log, and an evaluation harness measures success rate, guardrail catches, false alarms, interventions and latency. The company (NorthPay) is fictional and all data is synthetic. Standard-library Python only.

## Bullets (team level)
| Bullet | Evidence in the repository |
|---|---|
| Built a supervisor-pattern orchestrator that routes a ticket through a Planner, a Builder and a Tester over a JSON contract, with a bounded repair loop (at most 3 Builder attempts per task) and two recorded human approval gates | `orchestrator.py`, `human_gate.py`; ADR 0003; `docs/diagrams/state-machine.mmd` |
| Defined the shared agent contract and froze its Tester part with Team 3 (ADR 0001 Accepted): generated JSON Schemas for 6 message types, a frozen snapshot of the Tester contract, and contract tests that fail on any drift | `contract.py`, `export_schemas.py`, `schemas/`, `tests/frozen/tester_contract.json`; ADRs 0001, 0005 |
| Integrated other teams' agents without changing their code, through adapters and plug-in switches; Team 1's real Planner runs NP-101 to NP-103 end to end (7 of 7 demo tickets behave as expected) | `adapters/planner.py`, `adapters/builder.py`; ADR 0002; README "The Planner" |
| Layered guardrails: input checks, file-scope and branch checks (file names read by git itself, so no patch section can skip them), a secret scan of every patch, and independent verification of the Builder's own check report; all 4 red-team tickets blocked, 0 of 6 good tickets wrongly blocked (stand-in agents, small sample) | `guardrails.py`; ADR 0006; `evaluation_history.jsonl` |
| Append-only audit trail with a unique run id per run and full timestamps; reviewer-ready `pull_request.md` that never claims a human approved an automatic gate | `audit.py`, `pull_request.py`; `tests/test_audit.py` |
| Evaluation harness reporting the course's Section 10 metrics as a table over time, honest about what is measured with stand-in agents | `evaluate.py`; `evaluation_report.md` (rehearsal run) |
| 295 automated tests (about 3,250 lines of tests for about 3,600 lines of code), run on Python 3.11 to 3.13 in GitHub Actions on every push | `tests/`; `.github/workflows/ci.yml` |
| Independent audits of our own system found and fixed real defects before the demo: the approval gate rejected "yes", the audit log was wiped each session, and automatic approvals named a made-up reviewer | PRs #4 and #6; README "Known limitations" |

## Demo video
A 3-minute screen recording of one end-to-end run (NP-101 with the real Planner, both approval gates answered at the keyboard, the audit log and `pull_request.md` shown at the end). Recorded at the Dec 11 rehearsal from an export of the rehearsed commit, on the presentation laptop. Link: added here when the recording is uploaded.

## What we would do next
- Enforce token budgets (today only time limits are enforced).
- Run a linter and a coverage tool in the trusted checks, and use a real secret scanner (gitleaks) instead of five patterns.
- Get all three real agents to finish the golden tickets together (0 of 3 on Windows on Dec 11: the Builder's mock model edits a path the target does not have and its patches do not apply on Windows; the real Tester stops for a human by design, because it runs generated tests only in a network-isolated Linux sandbox and its secret scan needs Gitleaks).

## Individual bullets (each member edits their own; only claim what the repository shows)
- **KIEFERV:** author of most of the orchestration code (127 of 141 commits on `main` by Dec 11): contract, orchestrator, sandbox, guardrails, gates, adapters, memory, evaluation harness, schemas, diagrams, ADRs 0001–0006, CI.
- **Anthony Dominguez (Product Owner and Team Lead):** led two independent verification and validation audits of the layer (P003, P006); opened PRs #1, #2, #4, #5, #6, #7 (lowercase module names for fresh clones, contract compatibility with Team 3, approval-gate fix, documentation accuracy, append-only audit log, patch-scope and Windows-path fixes); ran the real-agent integration tests across all four teams' repositories and wrote each team's findings and asks (`docs/integration/`); set up the integration and Team 4 boards; built the offline demo package for the presentation laptop and the final presentation (`docs/presentation/`).
- **Stanley Lin (AI Practice Lead):** created and maintains the AI usage log; owns the AI-Assisted Development Report. 
- **Yoltic Salgado:** supported the team outside the repository: external support for the team and compiling resources for it. This work was done outside the repository, so it does not appear in the commit history (source: the Team Lead, Anthony Dominguez, Dec 11).
