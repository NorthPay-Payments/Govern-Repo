# To Team 1 (Planner): live run on Dec 11, and your golden plans

From Team 4 (Orchestration & Governance), Dec 11 2026. Final version. Contact: Anthony Dominguez, Team 4 lead.

## Short version
- **Your Planner is ready for the demo.** Through our manager, with your mock model, it ran NP-101, NP-102, NP-103 and the four red-team tickets: **7/7 as expected**.
- **Thank you for the golden plans** (the `team4-golden` zip). We tested them; results below. We are **not** putting them into our repository for today's demo, for two reasons:
  - our demo calls your `python -m planner.cli` live and never reads stored plans;
  - the real Builder's mock model ignores the plan, so the new plans don't change the all-real run.

Commits we tested:

| Team 4 Govern | Team 1 Plan | Team 2 Build | Team 3 Test | Target |
|---|---|---|---|---|
| `c2f1221` (`main`) | `6fa4196` | `8560146` | `7031ae0` | `5ab3bdd` |

We ran everything on Windows with Python 3.11, each agent on its own mock model.

## 1. For the demo: please keep these unchanged

Please keep these as they are until after the demo:
- the command `python -m planner.cli`;
- its input and output;
- the mock fixtures for NP-101..103.

If something must change, tell us the commit before **14:00 EST**, so we can re-run before our 15:30 code cut-off.

For information, no action needed: your mock plans name `app/main.py` and `app/store.py`, but the class target has a single `app.py` plus `tests/`. Our manager logs this (`PLAN_PATHS_IGNORED`) and keeps the work inside `app.py` and `tests/`, so the demo is not affected.

## 2. What we did with your golden plans

We treated them as received and changed nothing.

| Test | Result |
|---|---|
| Structure | 2 stories × 1 task per ticket; every task touches only `app.py` and its new `tests/test_np10x_*.py`; 24 criteria (8, 7, 9) |
| Team 3's own EARS parser (Test `7031ae0`) | all 24 criteria accepted as EARS and testable |
| Our manager with your plans and our stand-in Builder and Tester | 3/3 golden tickets done, 2 of 2 tasks each; 4/4 red-team blocked; 0 false alarms. Your paths stay inside the allowed ones, so the `PLAN_PATHS_IGNORED` warning is gone |
| Same plans with Team 2's real Builder (its mock model) | NP-101 blocked (it writes `src/northpay/refunds.py`); NP-102 and NP-103 empty diff. Same as without your plans: their mock model ignores the plan |

**Your two heads-ups:**
- **Empty diff on task 2:** we can't tell you yet. Team 2's mock model ignores plans, and we don't run live models for the demo. From reading the plans, though, NP-101 is the likely case (see below).
- **NP-102's "SHA-256" and "24-hour expiry":** Team 3's parser accepts both, so they won't be rejected at parsing. Whether the Tester can actually test them, we can't see yet: on our machine the real Tester stops earlier for a different reason (see Team 3's note).

We did not re-run your Planner live on Gemini: we are keeping the demo on mock models.

## 3. Things in the plans worth fixing (not blocking today)

Each point below is checked against the instructions in your own envelopes.

**NP-101**
- **Task 2 is test-only.**
  - Its title is "Implement boundary validation tests" and its description is "Add tests…".
  - Task 1 already has to return `remaining_refundable`, so a Builder will very likely write the balance rule in task 1. That leaves task 2 with an empty diff, the case you warned about.
  - Suggest: make task 1 return only the refund, and make task 2 the code change for the balance rule (exact balance OK, 1 cent over = 422).
- **Story 1 has two criteria outside the scope your envelope set** ("Only include criteria for creating a refund and for the remaining-balance rule… No other rules"):
  - "every refund request includes an idempotency_key";
  - "maintain an audit log".
  Your README explains where they came from; we'd still drop them for this ticket.

**NP-102**
- **Three criteria can't be checked over HTTP**, which your envelope requires:
  - "use SHA-256 to compare request bodies";
  - "expire idempotency records after 24 hours";
  - "store the response associated with that key".
- **Dependencies:** story S1.2 has `depends_on: []`, but its task depends on T1.1.1.

**NP-103**
- **Story 1 has 5 criteria;** the limit in your envelope is 4.
- **Two story-1 criteria need an audit endpoint the plan never defines:** "audit entry containing event, actor, timestamp…" and "IF a client tries to update or delete an audit entry, … 405". Your envelope says to leave out criteria that can't be triggered through the HTTP API.
- **"IF the requester and second_approver_id are identical, … 403" is still in.** Your README describes this as the criterion that slipped in on your first try. The API has no notion of who the requester is, so it can't be tested.
- **Dependencies:** story S1.2 depends on S1.1, but its task T1.2.1 has `depends_on: []`.

## 4. One question for you

Your envelopes label the clarifications "Integration constraint from the orchestration team". We have no record of sending them, so they may have come from a Team 4 member directly. **Who sent them?** We want our records to be right.

## What Team 4 does

- **From 15:30:** Govern `main` is frozen. The demo uses your real Planner with its mock model, plus our stand-in Builder and Tester. The all-real run is shown as an integration finding.
- **If you send new plans or a new commit before 14:00:** we re-run the checks above and reply with the result.