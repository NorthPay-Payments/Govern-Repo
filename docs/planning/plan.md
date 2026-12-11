# Integrated plan: NorthPay multi-agent SDLC (maintained by Team 4)

## 1. Vision and scope
Turn a NorthPay ticket into a reviewed pull request with AI agents, safely: a human approves the plan and the merge, every step is logged, and nothing reaches `main` without a recorded decision.

- **Team 1, Planner** (Plan-Repo): ticket to a plan of Builder tasks.
- **Team 2, Builder** (Build-Repo): task to a patch and a check report.
- **Team 3, Tester** (Test-Repo): patch to test results and a defect list.
- **Team 4, Orchestration and Governance** (Govern-Repo, this plan): the contract between them, mock agents, the orchestrator, guardrails, the two human gates, the audit trail, memory, and the evaluation harness.

In scope for Dec 11: golden tickets NP-101 to NP-103 and red-team tickets RT-1 to RT-4 on the class target repository (Target_Repo), demonstrated with the real Planner and stand-in Builder and Tester. Out of scope: a web UI (de-scoped first, as the brief allows; the review console is the command line), merging into the real `main` of Target_Repo, live paid models.

## 2. Stakeholders and roles
| Who | Role | Source |
|---|---|---|
| Course instructor | Client | brief p.1 |
| Anthony Dominguez | Team 4 Product Owner and Team Lead | team decision |
| Stanley Lin | AI Practice Lead (AI usage log, AI report) | team decision |
| KIEFERV | Main developer of the orchestration layer | commit history (127 of 141 commits on `main`, Dec 11) |
| Yoltic Salgado | Team 4 member: external support and compiling resources, outside the repository | team roster (GitHub team `lizards-bandits`); Team Lead's record, Dec 11 |
| Anthony Dominguez | Scrum Master, held together with the Product Owner role | brief p.4: "Roles may be shared in small teams" |
| KIEFERV | Tech Lead: design and technical decisions, ADRs 0001 to 0006 | `docs/adr/`, commit history |
| Anthony Dominguez | Quality Lead: Definition of Done, independent verification audits, integration test runs | audits P003 and P006; PRs #4 to #7 |
| Teams 1, 2, 3 | Neighbouring teams: supply agents, sample messages, and sign-off on contract changes | brief §6 |

RACI for the cross-team items Team 4 owns:

| Item | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Shared contract and schema files | Team 4 | Team 4 PO | Teams 1, 2, 3 | all |
| Contract change after freeze (RFC, ADR) | proposing team | Team 4 PO | every affected team | all |
| Mock agents | Team 4 | Team 4 PO | Teams 1, 2, 3 | all |
| Orchestrator, guardrails, gates, audit | Team 4 | Team 4 PO | Teams 1, 2, 3 | instructor |
| Evaluation harness and report | Team 4 | Team 4 PO | Teams 1, 2, 3 | instructor |

## 3. Work breakdown
Ten epics, 49 stories, 146 points: see `backlog.md`. Each story's tasks are its commits.

## 4. Release and sprint plan
The course plan sets the sprint goals (brief §7.3). Team 4's work ran from Nov 26 to Dec 11; `sprints.md` has the record of each sprint. "Planned deliverables" is the team's sprint plan; "Exit criteria" is what was done.

| Sprint | Course goal | Team 4 window | Planned deliverables | Exit criteria | Status |
|---|---|---|---|---|---|
| 0 Inception | plan, backlog, contract v0.1, risk register | Nov 26 to Nov 30 | Project plan, backlog, repository skeleton, agent roles, risk register, draft contracts | requirements and Team 4's responsibilities understood; repository set up | met |
| 1 Design | contract, walking skeleton with mocks | Dec 1 to Dec 2 | Architecture diagrams, refined agent contracts, Manager configuration, ADRs, orchestration workflow | contract v0.1 with validation; orchestrator, sandbox, guardrail, gate and audit modules | met |
| 2 Build | contract tests on mock inputs; contract frozen | Dec 3 to Dec 6 | Agent communication, Tester integration, result routing, memory component, contract tests, Architecture Design Document | stand-in agents; Tester contract locked by a frozen snapshot; Planner adapter | met |
| 3 Integrate | NP-101 end to end with both gates and an audit trail | Dec 7 to Dec 8 | Integrated workflow, approval gates, approval records, audit logging, PR workflow, NP-101 demonstration | NP-101 to NP-103 `done` with both gates recorded; diagrams; ADRs 0001 to 0006; evaluation harness | met (stand-in agents) |
| 4 Harden | all tickets evaluated, metrics, AI report, resume pack | Dec 9 to Dec 11 | Guardrails, sandbox restrictions, evaluation results, quality metrics, documentation, AI Usage Log, final demo | real Planner end to end; audit findings fixed; evaluation report; AI report; resume pack | in progress (Dec 11) |

Final demo: Dec 11, about 17:30. Code cut-off 15:30, rehearsal 15:30 to 16:00, and the demo runs from an exact export of the rehearsed commit.

## 5. Estimation
Story points (1, 2, 3, 5, 8), sized by the amount of work each story takes. Velocity in `sprints.md`: 2, 18, 38, 39 and 34 points for Sprints 0 to 4 (Sprint 4 to Dec 11). Each story has a priority (High, Medium, Low) and acceptance criteria in `backlog.md`.

## 6. Risk register
| # | Risk | Kind | Likelihood | Impact | Mitigation | Owner | Status (Dec 11) |
|---|---|---|---|---|---|---|---|
| R1 | Contract drift between teams breaks integration silently | cross-team | medium | high | One contract file, generated schemas, frozen Tester snapshot, contract tests on each side; change only by RFC and ADR | Team 4 | controlled: schemas match, ADR 0001 Accepted |
| R2 | The real Builder and Tester do not finish the golden tickets with Team 4's manager | cross-team | high | high | Demo uses the real Planner with the stand-in Builder and Tester; failure report for Team 2 | Team 2, Team 3 / Team 4 PO | open: all three real agents 0 of 3 on Windows (Builder mock model edits a path the target does not have; its patches do not apply on Windows; the Tester answers `needs_clarification` because it needs Linux and Gitleaks, as Team 3 confirmed on Dec 11) |
| R3 | AI-generated code or text is accepted without checking | AI | medium | high | Every AI use logged with what was verified; independent audits; tests before merge | AI Practice Lead | controlled: two audits, findings fixed |
| R4 | An AI assistant states wrong facts with confidence (it happened: the board requirement) | AI | medium | medium | Facts carry evidence and are checked before decisions | Team 4 PO | controlled |
| R5 | A live model exceeds its budget mid-run; token budgets are not enforced | AI / technical | medium | medium | Time limits enforced; demo uses mock models; token enforcement in backlog | Team 4 | open (S5.5) |
| R6 | A ticket or agent output gets past the guardrails (prompt injection, a second patch format) | security | low | high | Layered rules, secret scan, two human gates as backstop; known gaps listed in the README | Team 4 | open (S5.6), documented |
| R7 | Code reaches `main` without review (Definition of Done) | process | high | medium | Pull requests with a named reviewer; cut-off before the demo | Team 4 PO | open: several PRs merged with no recorded review |
| R8 | Most code depends on one developer | team | high | high | ADRs, README, diagrams and tests let others work on it; audits by a second person | Team 4 PO | open |
| R9 | A late change breaks the demo | schedule | medium | high | Cut-off 15:30, rehearsal, demo from an export of the rehearsed commit | Team 4 PO | planned |
| R10 | A secret or real data reaches a repository | security | low | high | Keys only in environment variables; secret scan of patches; synthetic data only | all | controlled |

## 7. Dependencies and integration plan
| Dependency | From | To | State (Dec 11) |
|---|---|---|---|
| Planner program (`python -m planner.cli`) and its recorded plans | Team 1 | Team 4 | works through our adapter: NP-101 to NP-103 `done` |
| Builder class `BuilderAgent(...).run(task)` | Team 2 | Team 4 | adapter written; editable install required; its mock model edits `src/northpay/refunds.py`, which the target does not have; its patches do not apply on Windows |
| Tester `tester_agent.adapter.run` | Team 3 | Team 4 | passes every `check_real_tester.py` check, but answers `needs_clarification` on NP-101, so the run stops for a human (by design: it runs generated tests only in a network-isolated Linux sandbox, and its history scan needs Gitleaks 8.19.1 or newer; the demo machine is Windows without Gitleaks); Team 3 tagged `v1.0.0` |
| Tester contract document v1.0, envelope "0.1" | Teams 3 and 4 | all | agreed; ADR 0001 Accepted |
| Shared integration board (brief p.4) | all teams | all | created Dec 11: GitHub Project "NorthPay Integration" in the NorthPay-Payments organisation |

Each team's findings and asks from the Dec 11 all-real runs: `docs/integration/`.

Integration order used: mocks first (all stand-ins), then each real agent alone with stand-ins for the other two, then all three real together.

## 8. Quality and test strategy
- **Definition of Ready:** the story names its acceptance check and the files it may change.
- **Definition of Done** (brief p.9): "Code is reviewed by a teammate and merged through a pull request", plus: the work follows the agent contracts and requirements; tests and verification steps pass; defects found are resolved or documented; the docs and audit records match the code. Honest note: much of Govern's code was pushed straight to `main`, and the pull requests that were used were merged with no recorded review.
- **Test levels:** unit tests; contract tests against the other teams' sample messages; a frozen-snapshot test for the Tester contract; a schema check; diagram-consistency tests; an end-to-end demo of 16 tickets; the evaluation harness. 295 tests on `main` `c2f1221`. CI runs on Python 3.11 to 3.13 on every push.

## 9. Communication and ceremonies
- **Pull requests:** pull requests and GitHub issues for changes.
- **Team channel:** a Discord channel inside the team.
- **Cross-team handoffs:** written packets, relayed by a person.
- **Contract changes:** the RFC and ADR route in `docs/contract-freeze.md`.

- **Scrum of Scrums:** Team 4's Product Owner represents the team. Cross-team dependencies and contract questions go through written handoff packets and the contract process; the Tester contract freeze was agreed with Team 3 this way (ADR 0001 Accepted).
- **Sprint reviews:** one at the end of each sprint, recorded in `sprints.md` (what was shown and what was decided). The Sprint 4 review is the final demo on Dec 11.

## 10. Tools and environments
- **Repository:** Govern-Repo, with `main` as the integration branch and feature branches for pull requests.
- **CI:** GitHub Actions.
- **Code:** Python 3.11+ standard library only.
- **Sandbox:** a git copy of Target_Repo per run.
- **Model access:** none in Team 4's code; the other agents use their own (mock models for the demo).
- **AI tools for development:** logged in `AI_LOG.md`.
- **Board:** the GitHub Projects "Team 4: Orchestration and Governance" (epic, story, task, status, owner) and "NorthPay Integration" (cross-team); `backlog.md` (product backlog) and `sprints.md` (sprint backlogs, board status at the end of each sprint, burndown).

## Revision history
| Date | Change |
|---|---|
| 2026-12-11 | Final version for the demo; backlog, sprint records and retrospective added alongside it in `docs/planning/`; per-team integration handoffs in `docs/integration/` |
