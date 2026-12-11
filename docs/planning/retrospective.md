# Retrospective: Team 4, end of project (2026-12-11)

Format from the brief (§7.4): start, stop, continue, and one improvement. Each point names the evidence behind it.

Facilitator: Anthony Dominguez (Product Owner and Team Lead). Prepared from the sprint records and the repository history, then reviewed by the team in the pull request that adds it.

## What went well (continue)
- **Contract first.** One contract file, generated schemas and a frozen Tester snapshot. Teams 1 and 3 plugged into our orchestrator without changing their message format, and Team 3 tagged `v1.0.0` against the agreed contract. Evidence: `contract.py`, `schemas/`, ADR 0001 Accepted.
- **Mocks first.** Stand-in agents let the orchestrator run end to end on Dec 7, before any real agent was ready. Evidence: commit `1221366`; 16 of 16 demo tickets.
- **Tests with every feature.** 295 tests, including tests that check the diagrams against the code. Evidence: `tests/`, CI.
- **Independent audits before the demo.** Two audits found real defects, and they were fixed before the demo: the gate rejected "yes", the audit log was wiped, auto mode named a made-up approver, a patch section could skip the file-scope check, and commands with Windows paths broke. Evidence: PRs #4, #6 and #7.

## What did not go well (stop)
- **Pushing straight to `main` and merging without review.** Most commits went straight to `main`, and pull requests #1, #2 and #4 to #7 were merged with no recorded review. That misses our Definition of Done. Evidence: GitHub history.
- **Leaving the AI usage log until the end.** Until the evening of Dec 10 the log had 5 entries, against at least 15 required; entries 6 to 16 were added that night. Evidence: `AI_LOG.md` history (`ce33945`).

## What to start
- **Review before merge.** Every change goes through a pull request with a named reviewer, and the reviewer approves on GitHub before the merge.
- **Planning records inside the repository.** Keep the board export, sprint notes and retrospectives in `docs/` at the end of each sprint.
- **Log AI use the same day.** Record each AI_LOG entry when the work happens, by the person who used the AI.
- **Test real agents early on every OS the team uses.** The Windows line-ending problem in the real Builder surfaced only on Dec 10.

## One improvement to track
**Every merge to `main` has a recorded review.** Owner: Anthony Dominguez (Team Lead). Measure: the share of merged pull requests with an approving review on GitHub (Dec 11, before the documentation pull request: 0 of 6).
