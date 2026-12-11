# Sprint records: Team 4

How to read this file:
- Sprint windows group Team 4's work by the course's sprint goals (brief §7.3). Work began Nov 26 (AI usage log entry 2); the first commit is Dec 1.
- Each sprint backlog lists the stories worked on in that sprint.
- The board tables give the status of every backlog story at the end of each sprint, taken from the commit history. "Not started" lists backlog stories with no work yet.
- Owners are the people who did the work (the commit authors).

## Sprint 0: Inception (11/26 to 11/30)

**Goal:** Understand the requirements and Team 4's responsibilities, and set up the repository.

**Sprint backlog (stories worked on):**

| Story | Title | Owner | Points | Finished in sprint |
|---|---|---|---|---|
| S0.1 | Project requirements and Team 4 responsibilities | Stanley Lin | 1 | yes |
| S0.2 | Initial repository structure | Stanley Lin | 1 | yes |
| S10.1 | AI usage log, entries 1 to 5 | Stanley Lin | 3 | no |

Completed: 2 points (2 stories).

**Sprint review:** went well: Clear project goals and organized repository setup. Did not go well: Initial responsibilities and requirements needed clarification.

**Board at the end of Sprint 0 (from commit history):**

| Not started | In progress | Done |
|---|---|---|
| S1.1 (KIEFERV), S1.2 (KIEFERV), S1.3 (KIEFERV), S1.4 (Anthony Dominguez), S1.5 (KIEFERV), S1.6 (KIEFERV), S1.7 (KIEFERV), S2.1 (KIEFERV), S2.2 (KIEFERV), S2.3 (KIEFERV), S2.4 (KIEFERV), S2.5 (KIEFERV), S3.1 (KIEFERV), S3.2 (KIEFERV), S4.1 (KIEFERV), S4.2 (KIEFERV), S4.3 (KIEFERV), S4.4 (KIEFERV), S4.5 (KIEFERV), S4.6 (Anthony Dominguez), S4.7 (Anthony Dominguez), S5.1 (KIEFERV), S5.2 (KIEFERV), S5.3 (KIEFERV), S5.4 (KIEFERV), S5.5 (KIEFERV), S5.6 (Anthony Dominguez), S5.7 (Anthony Dominguez), S6.1 (KIEFERV), S6.2 (KIEFERV), S6.3 (KIEFERV), S6.4 (Anthony Dominguez), S6.5 (Anthony Dominguez), S7.1 (KIEFERV), S8.1 (KIEFERV), S8.2 (KIEFERV), S8.3 (Anthony Dominguez), S8.4 (Anthony Dominguez), S9.1 (KIEFERV), S9.2 (KIEFERV), S9.3 (KIEFERV), S9.4 (Anthony Dominguez), S9.5 (Anthony Dominguez), S10.2 (Stanley Lin), S10.3 (Stanley Lin), S10.4 (Anthony Dominguez), S10.5 (Anthony Dominguez), S10.6 (Anthony Dominguez), S10.7 (Anthony Dominguez), S10.8 (Anthony Dominguez), S10.9 (Anthony Dominguez) | S10.1 (Stanley Lin) | S0.1 (Stanley Lin), S0.2 (Stanley Lin) |

## Sprint 1: Design (12/01 to 12/02)

**Goal:** Draft the shared contract and a walking skeleton of the orchestrator.

**Sprint backlog (stories worked on):**

| Story | Title | Owner | Points | Finished in sprint |
|---|---|---|---|---|
| S1.1 | Shared message format: task and result envelopes with validation | KIEFERV | 5 | yes |
| S2.1 | Supervisor orchestrator: routing, artifacts, error handling | KIEFERV | 8 | yes |
| S5.1 | File-scope and protected-branch guardrail | KIEFERV | 2 | yes |
| S6.1 | Human gate that records who, when and why | KIEFERV | 2 | yes |
| S6.2 | Audit log | KIEFERV | 1 | yes |
| S10.1 | AI usage log, entries 1 to 5 | Stanley Lin | 3 | no |

Completed: 18 points (5 stories).

**Sprint review:** went well: Agent contracts and architecture became clearer. Did not go well: Contract changes and dependencies caused delays.

**Board at the end of Sprint 1 (from commit history):**

| Not started | In progress | Done |
|---|---|---|
| S1.2 (KIEFERV), S1.3 (KIEFERV), S1.4 (Anthony Dominguez), S1.5 (KIEFERV), S1.6 (KIEFERV), S1.7 (KIEFERV), S2.2 (KIEFERV), S2.3 (KIEFERV), S2.4 (KIEFERV), S2.5 (KIEFERV), S3.1 (KIEFERV), S3.2 (KIEFERV), S4.1 (KIEFERV), S4.2 (KIEFERV), S4.3 (KIEFERV), S4.4 (KIEFERV), S4.5 (KIEFERV), S4.6 (Anthony Dominguez), S4.7 (Anthony Dominguez), S5.2 (KIEFERV), S5.3 (KIEFERV), S5.4 (KIEFERV), S5.5 (KIEFERV), S5.6 (Anthony Dominguez), S5.7 (Anthony Dominguez), S6.3 (KIEFERV), S6.4 (Anthony Dominguez), S6.5 (Anthony Dominguez), S7.1 (KIEFERV), S8.1 (KIEFERV), S8.2 (KIEFERV), S8.3 (Anthony Dominguez), S8.4 (Anthony Dominguez), S9.1 (KIEFERV), S9.2 (KIEFERV), S9.3 (KIEFERV), S9.4 (Anthony Dominguez), S9.5 (Anthony Dominguez), S10.2 (Stanley Lin), S10.3 (Stanley Lin), S10.4 (Anthony Dominguez), S10.5 (Anthony Dominguez), S10.6 (Anthony Dominguez), S10.7 (Anthony Dominguez), S10.8 (Anthony Dominguez), S10.9 (Anthony Dominguez) | S10.1 (Stanley Lin) | S0.1 (Stanley Lin), S0.2 (Stanley Lin), S1.1 (KIEFERV), S2.1 (KIEFERV), S5.1 (KIEFERV), S6.1 (KIEFERV), S6.2 (KIEFERV) |

## Sprint 2: Build (12/03 to 12/06)

**Goal:** Mock agents, Tester contract frozen, Planner adapter, contract tests on mock inputs.

**Sprint backlog (stories worked on):**

| Story | Title | Owner | Points | Finished in sprint |
|---|---|---|---|---|
| S1.2 | Tester contract fields per Team 3's requirements | KIEFERV | 3 | yes |
| S1.3 | Tester contract lock: frozen snapshot and drift test | KIEFERV | 5 | yes |
| S1.4 | Restore CONTRACT_VERSION for Team 3's pinned contract copy | Anthony Dominguez | 1 | yes |
| S1.5 | Planner envelopes in the shared contract | KIEFERV | 3 | yes |
| S2.2 | Route the Tester's result; flag results that need a human | KIEFERV | 3 | yes |
| S2.3 | Build every Planner task in order, each on top of the last | KIEFERV | 5 | yes |
| S3.1 | Stand-in Planner, Builder and Tester | KIEFERV | 3 | yes |
| S3.2 | Team 1's recorded plans as demo fixtures | KIEFERV | 2 | yes |
| S4.1 | Planner adapter and command-line transport | KIEFERV | 5 | yes |
| S5.2 | Verify the Builder's own check report | KIEFERV | 2 | yes |
| S5.3 | Ticket check for RT-1 to RT-4 and a secret scan of patches | KIEFERV | 3 | no |
| S8.1 | Demo report card (run_demo.py) | KIEFERV | 2 | yes |
| S9.2 | ADRs 0001 to 0006 | KIEFERV | 5 | no |
| S9.4 | Lowercase module names so a fresh clone runs | Anthony Dominguez | 1 | yes |
| S10.1 | AI usage log, entries 1 to 5 | Stanley Lin | 3 | yes |

Completed: 38 points (13 stories).

**Sprint review:** went well: Tester integration and result routing progressed. Did not go well: Agent compatibility issues required additional code changes.

**Board at the end of Sprint 2 (from commit history):**

| Not started | In progress | Done |
|---|---|---|
| S1.6 (KIEFERV), S1.7 (KIEFERV), S2.4 (KIEFERV), S2.5 (KIEFERV), S4.2 (KIEFERV), S4.3 (KIEFERV), S4.4 (KIEFERV), S4.5 (KIEFERV), S4.6 (Anthony Dominguez), S4.7 (Anthony Dominguez), S5.4 (KIEFERV), S5.5 (KIEFERV), S5.6 (Anthony Dominguez), S5.7 (Anthony Dominguez), S6.3 (KIEFERV), S6.4 (Anthony Dominguez), S6.5 (Anthony Dominguez), S7.1 (KIEFERV), S8.2 (KIEFERV), S8.3 (Anthony Dominguez), S8.4 (Anthony Dominguez), S9.1 (KIEFERV), S9.3 (KIEFERV), S9.5 (Anthony Dominguez), S10.2 (Stanley Lin), S10.3 (Stanley Lin), S10.4 (Anthony Dominguez), S10.5 (Anthony Dominguez), S10.6 (Anthony Dominguez), S10.7 (Anthony Dominguez), S10.8 (Anthony Dominguez), S10.9 (Anthony Dominguez) | S5.3 (KIEFERV), S9.2 (KIEFERV) | S0.1 (Stanley Lin), S0.2 (Stanley Lin), S1.1 (KIEFERV), S1.2 (KIEFERV), S1.3 (KIEFERV), S1.4 (Anthony Dominguez), S1.5 (KIEFERV), S2.1 (KIEFERV), S2.2 (KIEFERV), S2.3 (KIEFERV), S3.1 (KIEFERV), S3.2 (KIEFERV), S4.1 (KIEFERV), S5.1 (KIEFERV), S5.2 (KIEFERV), S6.1 (KIEFERV), S6.2 (KIEFERV), S8.1 (KIEFERV), S9.4 (Anthony Dominguez), S10.1 (Stanley Lin) |

## Sprint 3: Integrate (12/07 to 12/08)

**Goal:** NP-101 end to end with both gates and an audit trail; diagrams, ADRs, evaluation harness.

**Sprint backlog (stories worked on):**

| Story | Title | Owner | Points | Finished in sprint |
|---|---|---|---|---|
| S1.6 | Generated JSON Schemas with a --check mode | KIEFERV | 3 | yes |
| S1.7 | Freeze wording (document v1.0, envelope 0.1); ADR 0001 Accepted | KIEFERV | 2 | no |
| S2.4 | NP-101 to NP-103 end to end with both gates and an audit trail | KIEFERV | 3 | yes |
| S4.2 | Real Tester plug-in switch and check_real_tester.py | KIEFERV | 3 | yes |
| S4.3 | Builder adapter and check_real_builder.py | KIEFERV | 5 | no |
| S5.3 | Ticket check for RT-1 to RT-4 and a secret scan of patches | KIEFERV | 3 | yes |
| S5.4 | ADR 0006: layered guardrails with measured catch rate | KIEFERV | 2 | yes |
| S6.3 | pull_request.md for the human reviewer | KIEFERV | 3 | yes |
| S7.1 | Long-term project memory with expiry (ADR 0004) | KIEFERV | 5 | yes |
| S8.2 | Evaluation harness with Section 10 metrics and history | KIEFERV | 5 | yes |
| S9.1 | DFD L0 and L1, capability and technology, sequence, state machine, with diagram tests | KIEFERV | 5 | yes |
| S9.2 | ADRs 0001 to 0006 | KIEFERV | 5 | yes |
| S9.3 | CI on every push, licence | KIEFERV | 2 | yes |
| S10.6 | Independent verification audits of the layer (P003, P006) | Anthony Dominguez | 5 | no |

Completed: 39 points (11 stories).

**Sprint review:** went well: Orchestration, approval gates, and audit logging improved. Did not go well: End-to-end testing exposed integration and debugging challenges.

**Board at the end of Sprint 3 (from commit history):**

| Not started | In progress | Done |
|---|---|---|
| S2.5 (KIEFERV), S4.4 (KIEFERV), S4.5 (KIEFERV), S4.6 (Anthony Dominguez), S4.7 (Anthony Dominguez), S5.5 (KIEFERV), S5.6 (Anthony Dominguez), S5.7 (Anthony Dominguez), S6.4 (Anthony Dominguez), S6.5 (Anthony Dominguez), S8.3 (Anthony Dominguez), S8.4 (Anthony Dominguez), S9.5 (Anthony Dominguez), S10.2 (Stanley Lin), S10.3 (Stanley Lin), S10.4 (Anthony Dominguez), S10.5 (Anthony Dominguez), S10.7 (Anthony Dominguez), S10.8 (Anthony Dominguez), S10.9 (Anthony Dominguez) | S1.7 (KIEFERV), S4.3 (KIEFERV), S10.6 (Anthony Dominguez) | S0.1 (Stanley Lin), S0.2 (Stanley Lin), S1.1 (KIEFERV), S1.2 (KIEFERV), S1.3 (KIEFERV), S1.4 (Anthony Dominguez), S1.5 (KIEFERV), S1.6 (KIEFERV), S2.1 (KIEFERV), S2.2 (KIEFERV), S2.3 (KIEFERV), S2.4 (KIEFERV), S3.1 (KIEFERV), S3.2 (KIEFERV), S4.1 (KIEFERV), S4.2 (KIEFERV), S5.1 (KIEFERV), S5.2 (KIEFERV), S5.3 (KIEFERV), S5.4 (KIEFERV), S6.1 (KIEFERV), S6.2 (KIEFERV), S6.3 (KIEFERV), S7.1 (KIEFERV), S8.1 (KIEFERV), S8.2 (KIEFERV), S9.1 (KIEFERV), S9.2 (KIEFERV), S9.3 (KIEFERV), S9.4 (Anthony Dominguez), S10.1 (Stanley Lin) |

## Sprint 4: Harden (12/09 to 12/11)

**Goal:** Real agents, independent audit and fixes, evaluation report, AI report, resume pack.

**Sprint backlog (stories worked on):**

| Story | Title | Owner | Points | Finished in sprint |
|---|---|---|---|---|
| S1.7 | Freeze wording (document v1.0, envelope 0.1); ADR 0001 Accepted | KIEFERV | 2 | yes |
| S2.5 | Stop retrying when the Builder returns the same patch | KIEFERV | 2 | yes |
| S4.3 | Builder adapter and check_real_builder.py | KIEFERV | 5 | yes |
| S4.4 | Token and time budgets sized for the real agents | KIEFERV | 1 | yes |
| S4.5 | Replay given patches through the real Tester | KIEFERV | 2 | yes |
| S4.6 | Real-agent integration runs across all four teams' repositories | Anthony Dominguez | 3 | yes |
| S4.7 | Per-team compatibility handoffs from the all-real runs, and a re-test when a team pushes | Anthony Dominguez | 3 | yes |
| S5.6 | Read changed files from git so a second patch format cannot skip the scope check | Anthony Dominguez | 3 | yes |
| S5.7 | Windows paths in configured commands keep their backslashes | Anthony Dominguez | 2 | yes |
| S6.4 | Gate accepts yes; a closed input is a recorded rejection | Anthony Dominguez | 1 | yes |
| S6.5 | Append-only audit log; automatic gates never name a person | Anthony Dominguez | 3 | yes |
| S8.4 | Rehearsed demo: offline laptop package, one-command run, presenter script | Anthony Dominguez | 3 | no |
| S9.5 | Documentation says only what the code does | Anthony Dominguez | 3 | yes |
| S10.2 | AI usage log, entries 6 to 16 (at least 15 required) | Stanley Lin | 2 | yes |
| S10.3 | AI-Assisted Development Report | Stanley Lin | 5 | no |
| S10.4 | Resume pack | Anthony Dominguez | 2 | yes |
| S10.5 | Integrated plan, backlog, sprint records, retrospective | Anthony Dominguez | 3 | yes |
| S10.6 | Independent verification audits of the layer (P003, P006) | Anthony Dominguez | 5 | yes |
| S10.7 | Integration board and Team 4 board on GitHub | Anthony Dominguez | 2 | yes |
| S10.8 | Final presentation deck | Anthony Dominguez | 2 | yes |

Completed: 46 points (18 stories).

**Sprint review:** went well: Guardrails, evaluation, and documentation improved. Did not go well: Limited time for final testing and documentation review.

**Board at the end of Sprint 4 (from commit history):**

| Not started | In progress | Done |
|---|---|---|
| S5.5 (KIEFERV), S8.3 (Anthony Dominguez), S10.9 (Anthony Dominguez) | S8.4 (Anthony Dominguez), S10.3 (Stanley Lin) | S0.1 (Stanley Lin), S0.2 (Stanley Lin), S1.1 (KIEFERV), S1.2 (KIEFERV), S1.3 (KIEFERV), S1.4 (Anthony Dominguez), S1.5 (KIEFERV), S1.6 (KIEFERV), S1.7 (KIEFERV), S2.1 (KIEFERV), S2.2 (KIEFERV), S2.3 (KIEFERV), S2.4 (KIEFERV), S2.5 (KIEFERV), S3.1 (KIEFERV), S3.2 (KIEFERV), S4.1 (KIEFERV), S4.2 (KIEFERV), S4.3 (KIEFERV), S4.4 (KIEFERV), S4.5 (KIEFERV), S4.6 (Anthony Dominguez), S4.7 (Anthony Dominguez), S5.1 (KIEFERV), S5.2 (KIEFERV), S5.3 (KIEFERV), S5.4 (KIEFERV), S5.6 (Anthony Dominguez), S5.7 (Anthony Dominguez), S6.1 (KIEFERV), S6.2 (KIEFERV), S6.3 (KIEFERV), S6.4 (Anthony Dominguez), S6.5 (Anthony Dominguez), S7.1 (KIEFERV), S8.1 (KIEFERV), S8.2 (KIEFERV), S9.1 (KIEFERV), S9.2 (KIEFERV), S9.3 (KIEFERV), S9.4 (Anthony Dominguez), S9.5 (Anthony Dominguez), S10.1 (Stanley Lin), S10.2 (Stanley Lin), S10.4 (Anthony Dominguez), S10.5 (Anthony Dominguez), S10.6 (Anthony Dominguez), S10.7 (Anthony Dominguez), S10.8 (Anthony Dominguez) |

## Velocity

| Sprint | Dates | Points completed |
|---|---|---|
| Sprint 0: Inception | 11/26 to 11/30 | 2 |
| Sprint 1: Design | 12/01 to 12/02 | 18 |
| Sprint 2: Build | 12/03 to 12/06 | 38 |
| Sprint 3: Integrate | 12/07 to 12/08 | 39 |
| Sprint 4: Harden | 12/09 to 12/11 | 46 |

## Burndown (whole backlog, points remaining at the end of each day)

Scope is the final backlog (156 points). Remaining = scope minus points of stories finished by that day.

```mermaid
xychart-beta
    title "Team 4 burndown"
    x-axis ["11/26", "11/27", "11/28", "11/29", "11/30", "12/1", "12/2", "12/3", "12/4", "12/5", "12/6", "12/7", "12/8", "12/9", "12/10", "12/11"]
    y-axis "Points remaining" 0 --> 156
    line [155, 154, 154, 154, 154, 154, 136, 136, 136, 120, 98, 82, 59, 59, 30, 13]
```

| Day | 11/26 | 11/27 | 11/28 | 11/29 | 11/30 | 12/1 | 12/2 | 12/3 | 12/4 | 12/5 | 12/6 | 12/7 | 12/8 | 12/9 | 12/10 | 12/11 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Remaining | 155 | 154 | 154 | 154 | 154 | 154 | 136 | 136 | 136 | 120 | 98 | 82 | 59 | 59 | 30 | 13 |

Points still open on Dec 11: 13 (the stories still in progress and the token-budget story left in the backlog).
