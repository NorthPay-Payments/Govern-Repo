# Product backlog: Team 4, Orchestration and Governance

Scope: 54 stories, 156 points, in 10 epics. Status as of 2026-12-11; items marked (Dec 11) are planned for the final day.

## E1 Shared contract and schemas (22 of 22 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S1.1 | Shared message format: task and result envelopes with validation | KIEFERV | High | 5 | Sprint 0 | 12-01 | 12-02 | Done | Inputs, outputs, and responsibilities are documented; Builder inputs, outputs, artifacts, and errors are defined. | 8b3eb7b, f8c0757, 94d7d2c |
| S1.2 | Tester contract fields per Team 3's requirements | KIEFERV | High | 3 | Sprint 1 | 12-05 | 12-05 | Done | Tester inputs, test results, and failure codes are defined. | a39574d |
| S1.3 | Tester contract lock: frozen snapshot and drift test | KIEFERV | High | 5 | Sprint 1 | 12-05 | 12-06 | Done | Tester inputs, test results, and failure codes are defined, and a test fails if they drift. | 233ef78, 41061e5, 77f7adb |
| S1.4 | Restore CONTRACT_VERSION for Team 3's pinned contract copy | Anthony Dominguez | High | 1 | - | 12-06 | 12-06 | Done | Team 3's pinned copy of the contract imports and its compatibility test passes. | PR #2 |
| S1.5 | Planner envelopes in the shared contract | KIEFERV | High | 3 | - | 12-06 | 12-06 | Done | Planner tasks and results are defined in the shared contract and validated. | 9352272, 951e9bf |
| S1.6 | Generated JSON Schemas with a --check mode | KIEFERV | High | 3 | - | 12-08 | 12-08 | Done | Schemas are generated from contract.py, and the check fails when they drift. | 7072784, bc4174e |
| S1.7 | Freeze wording (document v1.0, envelope 0.1); ADR 0001 Accepted | KIEFERV | High | 2 | - | 12-08 | 12-10 | Done | The Tester contract is frozen in both repositories and ADR 0001 is Accepted. | caf14c2, 9ff98a8 |

## E2 Orchestrator (21 of 21 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S2.1 | Supervisor orchestrator: routing, artifacts, error handling | KIEFERV | High | 8 | Sprint 1 | 12-02 | 12-02 | Done | Manager sends requests and receives structured responses; agent outputs are saved in expected locations. | a04d9db, 55eb76b |
| S2.2 | Route the Tester's result; flag results that need a human | KIEFERV | High | 3 | Sprint 2 | 12-05 | 12-05 | Done | Defects return to Builder; other failures stop; clarification requests go to a human. | 8ac27ee, aa7c9b6, f17064f |
| S2.3 | Build every Planner task in order, each on top of the last | KIEFERV | High | 5 | Sprint 3 | 12-06 | 12-06 | Done | Manager coordinates agents in the correct sequence. | 62bac69, c6f701d |
| S2.4 | NP-101 to NP-103 end to end with both gates and an audit trail | KIEFERV | High | 3 | Sprint 3 | 12-07 | 12-07 | Done | Workflow includes both approval gates and an audit trail. | 1221366 |
| S2.5 | Stop retrying when the Builder returns the same patch | KIEFERV | Medium | 2 | Sprint 3 | 12-10 | 12-10 | Done | When the Builder returns the same patch again, the manager stops instead of retrying. | da17817 |

## E3 Mock agents (5 of 5 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S3.1 | Stand-in Planner, Builder and Tester | KIEFERV | High | 3 | Sprint 2 | 12-05 | 12-05 | Done | Mock inputs and outputs are validated against contracts. | 3b9e64c, 1ff7941, 987a6d4 |
| S3.2 | Team 1's recorded plans as demo fixtures | KIEFERV | Medium | 2 | - | 12-06 | 12-06 | Done | The demo runs on Team 1's recorded plans without a live Planner. | 7f0655c, cc71bc6 |

## E4 Real-agent integration (22 of 22 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S4.1 | Planner adapter and command-line transport | KIEFERV | High | 5 | Sprint 2 | 12-06 | 12-06 | Done | The manager runs Team 1's Planner as a separate program and accepts its result only if it follows the contract. | a3fd9f5, a4a6cb3, 5f68549 |
| S4.2 | Real Tester plug-in switch and check_real_tester.py | KIEFERV | High | 3 | Sprint 2 | 12-07 | 12-07 | Done | Manager invokes Tester and receives results. | 4b6ca45 |
| S4.3 | Builder adapter and check_real_builder.py | KIEFERV | High | 5 | - | 12-07 | 12-10 | Done | The manager runs Team 2's Builder through an adapter, and check_real_builder.py reports what works. | 8916a04, 254fdb1, a0ea92c |
| S4.4 | Token and time budgets sized for the real agents | KIEFERV | High | 1 | Sprint 4 | 12-10 | 12-10 | Done | The budgets sent to each agent are large enough for the real agents on the golden tickets. | 83b5a41 |
| S4.5 | Replay given patches through the real Tester | KIEFERV | Medium | 2 | - | 12-10 | 12-10 | Done | A saved patch can be replayed through the real Tester. | ece76b1, d75446b |
| S4.6 | Real-agent integration runs across all four teams' repositories | Anthony Dominguez | High | 3 | Sprint 3 | 12-10 | 12-10 | Done | Each real agent is run through the manager on the golden tickets; each result is recorded, and issues on Team 4's side are fixed and retested. | README Known limitations (PR #5) |
| S4.7 | Per-team compatibility handoffs from the all-real runs, and a re-test when a team pushes | Anthony Dominguez | High | 3 | - | 12-11 | 12-11 | Done | Each team receives only its own findings and asks, and a team's push can be re-tested and given a go or no-go. | docs/integration/ |

## E5 Guardrails (14 of 17 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S5.1 | File-scope and protected-branch guardrail | KIEFERV | High | 2 | Sprint 4 | 12-02 | 12-02 | Done | Execution is limited to approved operations and resources. | f568716 |
| S5.2 | Verify the Builder's own check report | KIEFERV | High | 2 | - | 12-05 | 12-05 | Done | The manager re-runs the checks itself instead of trusting the Builder's report alone. | 436e258 |
| S5.3 | Ticket check for RT-1 to RT-4 and a secret scan of patches | KIEFERV | High | 3 | Sprint 4 | 12-06 | 12-08 | Done | Inputs and agent actions are checked against safety rules; potential secrets in generated changes are detected; dependency allow-lists are enforced. | 5d249ef, 2630375 |
| S5.4 | ADR 0006: layered guardrails with measured catch rate | KIEFERV | Medium | 2 | - | 12-08 | 12-08 | Done | ADR 0006 records the guardrail layers and the measured catch rate. | 6f4b035 |
| S5.5 | Enforce token budgets | KIEFERV | High | 3 | Sprint 4 | - | - | To do | Token budgets are enforced. | README Known limitations |
| S5.6 | Read changed files from git so a second patch format cannot skip the scope check | Anthony Dominguez | High | 3 | - | 12-11 | 12-11 | Done | A patch section without a diff --git header is still scope-checked, so a mixed patch is blocked. | PR #7 (audit VF-04) |
| S5.7 | Windows paths in configured commands keep their backslashes | Anthony Dominguez | Medium | 2 | - | 12-11 | 12-11 | Done | A full Windows path in a configured command runs. | PR #7 (audit VF-08) |

## E6 Human gates, audit trail and PR output (10 of 10 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S6.1 | Human gate that records who, when and why | KIEFERV | High | 2 | Sprint 3 | 12-02 | 12-02 | Done | Human approval is required before building and before merge or PR progression. | 81b442f, 2048c62 |
| S6.2 | Audit log | KIEFERV | High | 1 | Sprint 3 | 12-02 | 12-02 | Done | Each run has a unique ID and agent steps are recorded. | c3e9fae, 392e11a |
| S6.3 | pull_request.md for the human reviewer | KIEFERV | Medium | 3 | Sprint 3 | 12-08 | 12-08 | Done | Workflow prepares pull-request details for completed work. | 99461e0 |
| S6.4 | Gate accepts yes; a closed input is a recorded rejection | Anthony Dominguez | High | 1 | Sprint 3 | 12-10 | 12-10 | Done | Records include decision, person, timestamp, and reason where provided. | PR #4 |
| S6.5 | Append-only audit log; automatic gates never name a person | Anthony Dominguez | High | 3 | Sprint 3 | 12-10 | 12-10 | Done | Audit records are append-only and history is retained. | PR #6 |

## E7 Memory (5 of 5 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S7.1 | Long-term project memory with expiry (ADR 0004) | KIEFERV | Medium | 5 | Sprint 2 | 12-07 | 12-07 | Done | Project context can be stored and retrieved. | 61bf6b0 |

## E8 Evaluation harness (7 of 11 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S8.1 | Demo report card (run_demo.py) | KIEFERV | High | 2 | Sprint 2 | 12-05 | 12-05 | Done | Basic workflow executes and returns a structured result. | d102d87 |
| S8.2 | Evaluation harness with Section 10 metrics and history | KIEFERV | High | 5 | Sprint 4 | 12-07 | 12-08 | Done | Normal and adversarial test cases are executed and recorded; evaluation reports include measurable quality and reliability results; evaluation scripts can be rerun with consistent inputs. | 1221366, evaluation_history.jsonl |
| S8.3 | Evaluation report from the rehearsal | Anthony Dominguez | High | 1 | Sprint 4 | - | - | To do | The evaluation report from the rehearsed commit is in the repository. | (Dec 11, after the rehearsal) |
| S8.4 | Rehearsed demo: offline laptop package, one-command run, presenter script | Anthony Dominguez | High | 3 | Sprint 4 | 12-11 | - | In progress | The demo runs from a copied package on the presentation laptop with no network: checks, demo with manual gates, evaluation, findings. | (Dec 11, rehearsal) |

## E9 Architecture and documentation (17 of 17 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S0.2 | Initial repository structure | Stanley Lin | High | 1 | Sprint 0 | 11-26 | 11-26 | Done | Required folders and starter files are created. | AI_LOG entry 2 |
| S9.1 | DFD L0 and L1, capability and technology, sequence, state machine, with diagram tests | KIEFERV | Medium | 5 | Sprint 1 | 12-07 | 12-07 | Done | Architecture diagrams and ADRs are prepared. | 909d459 |
| S9.2 | ADRs 0001 to 0006 | KIEFERV | Medium | 5 | Sprint 1 | 12-05 | 12-08 | Done | Architecture diagrams and ADRs are prepared. | fbf3f92, cc71bc6, 61bf6b0, caf14c2, 6f4b035 |
| S9.3 | CI on every push, licence | KIEFERV | Medium | 2 | - | 12-08 | 12-08 | Done | Every push runs the tests, the schema check and an end-to-end smoke run; the repository has a licence. | ae64bd0, 35fcc47 |
| S9.4 | Lowercase module names so a fresh clone runs | Anthony Dominguez | High | 1 | Sprint 3 | 12-05 | 12-06 | Done | Discovered issues are documented, fixed, and retested. | PR #1 |
| S9.5 | Documentation says only what the code does | Anthony Dominguez | High | 3 | Sprint 4 | 12-10 | 12-10 | Done | README and architecture documents are updated. | PR #5 |

## E10 Process, AI practice and verification (20 of 26 points done)

| Story | Title | Owner | Priority | Points | Planned in | Started | Done | Status (Dec 11) | Acceptance criteria | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| S0.1 | Project requirements and Team 4 responsibilities | Stanley Lin | High | 1 | Sprint 0 | 11-27 | 11-27 | Done | Goals and responsibilities are documented. | AI_LOG entry 1 |
| S10.1 | AI usage log, entries 1 to 5 | Stanley Lin | High | 3 | Sprint 4 | 11-27 | 12-05 | Done | Each AI use is logged with its prompt, output, verification and outcome. | b59e71e, c91e6b5 |
| S10.2 | AI usage log, entries 6 to 16 (at least 15 required) | Stanley Lin | High | 2 | Sprint 4 | 12-10 | 12-10 | Done | Each AI use is logged with its prompt, output, verification and outcome; at least 15 entries. | ce33945 |
| S10.3 | AI-Assisted Development Report | Stanley Lin | High | 5 | Sprint 4 | 12-10 | - | In progress | The AI-Assisted Development Report is complete. | (Dec 11) |
| S10.4 | Resume pack | Anthony Dominguez | High | 2 | Sprint 4 | 12-10 | 12-11 | Done | Every claim in the resume pack points to evidence in the repository. | docs/resume-pack.md |
| S10.5 | Integrated plan, backlog, sprint records, retrospective | Anthony Dominguez | High | 3 | Sprint 0 | 12-10 | 12-11 | Done | Project plan, backlog, sprint records and retrospective are in the repository. | docs/planning/ |
| S10.6 | Independent verification audits of the layer (P003, P006) | Anthony Dominguez | Medium | 5 | - | 12-07 | 12-10 | Done | Independent audits are run, and each finding is fixed or listed as a known limitation. | findings fixed in PRs #4, #5, #6 |
| S10.7 | Integration board and Team 4 board on GitHub | Anthony Dominguez | High | 2 | - | 12-11 | 12-11 | Done | One GitHub Project for cross-team dependencies and contract changes, tagged by team, and a Team 4 board showing epic, story, task, status and owner. | NorthPay-Payments org projects |
| S10.8 | Final presentation deck | Anthony Dominguez | Medium | 2 | - | 12-11 | 12-11 | Done | The final presentation claims only measured numbers and says who owned what. | docs/presentation/ |
| S10.9 | 3-minute demo video | Anthony Dominguez | High | 1 | Sprint 4 | - | - | To do | Demo shows workflow, approvals, guardrails, audit trail, and evaluation. | (Dec 11, rehearsal recording) |

Tasks: each story's tasks are its commits (listed in the evidence column; `git show <id>` shows each one).

**Priority:** High = required for core workflow; Medium = important supporting work; Low = optional enhancement. **Planned in:** the sprint the story was planned for in the team's sprint plan (- = not in the sprint plan); Started and Done give when the work happened. **Acceptance criteria:** from the sprint plan where the story is in it; for the others, what the story delivers.
