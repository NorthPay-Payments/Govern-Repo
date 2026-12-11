# To Team 3 (Tester): what the live run on Dec 11 needs

From Team 4 (Orchestration & Governance), Dec 11 2026. Final version. Contact: Anthony Dominguez, Team 4 lead.

## Short version

For the demo, our manager runs each ticket through three agents: Team 1's Planner, Team 2's Builder and your Tester. We ran it this morning with your Tester on its own **mock** model, on Windows with Python 3.11, against the class target (`Target_Repo`).
- **Your Tester connects and follows the contract,** but it doesn't reach a pass or a fail on our machine.
- It stops because Gitleaks isn't installed here, which is your secret check doing its job.
- **No contract change is asked for:** the Tester contract stays frozen (document v1.0, envelope "0.1").

**Proposed deadline:** please answer the question in section 1 by **14:00 EST**, so we can set up and re-run before our 15:30 code cut-off.
- If your `main` moves past `7031ae0` before then, tell us the commit.

Commits we tested:

| Team 4 Govern | Team 1 Plan | Team 2 Build | Team 3 Test | Target |
|---|---|---|---|---|
| `c2f1221` (`main`) | `6fa4196` | `8560146` | `7031ae0` | `5ab3bdd` |

## How to reproduce it (10 minutes)

1. Make a fresh Python 3.11 virtual environment.
2. Install your package.
3. Get Team 4's Govern repo at `c2f1221`. It needs only the standard library.
4. Run these from an empty folder:

```bash
export NORTHPAY_ARTIFACTS_DIR="$PWD/art" TESTER_LLM=mock
unset GEMINI_API_KEY LLM_API_KEY                   # mock models only
python <govern>/check_real_tester.py <target>      # should pass AND end with a passed/failed status
NORTHPAY_TESTER=real python <govern>/run_demo.py <target>   # your Tester, our stand-in Planner and Builder
```

`check_real_tester.py` prints a report addressed to your team. It never changes the target; it works on copies.

## What we see

- `check_real_tester`: **ALL CHECKS PASSED**. But the status is `needs_clarification`, so the manager stops the ticket and asks a human.
- When we called it directly with one EARS criterion, "WHEN a refund exceeds the refundable balance THE SYSTEM SHALL return 422", it answered:
  ```
  status: needs_clarification
  errors: inconclusive: "Gitleaks history scan did not run: Git or Gitleaks is unavailable."
  ```
- Gitleaks isn't installed on our demo machine. Your README asks for Gitleaks 8.19.1 or newer on `PATH`.

## 1. Please confirm the demo setup (the one ask)

- **Is Gitleaks 8.19.1+ on `PATH` enough?** On Windows with Python 3.11 and `TESTER_LLM=mock`, is that everything your Tester needs to return `passed` or `failed` on NP-101?
- **Or does it need more?** For example Bandit, pytest, a config value, or Linux/WSL2. Your backup demo mentions Linux or WSL2.
- **If you've run it on Windows:** which Gitleaks version did you use?

## 2. Criteria: checked on our side, for your information

We ran your own parser (`tester_agent.generation.criteria.parse_all`, at `7031ae0`) over the criteria the live run can send you:
- **Team 1's mock plans** for NP-101..103 (Plan `6fa4196`): 29 criteria, **all accepted**.
- **Team 1's new golden plans** (sent to us today): 24 criteria, **all accepted**.

So nothing will be rejected at parsing. Team 1 asks whether your Tester will push back at testing time on two criteria in NP-102's new plan:
- "THE SYSTEM SHALL use SHA-256 to compare request bodies";
- "THE SYSTEM SHALL expire idempotency records after 24 hours".

Neither is visible over HTTP. If you can, tell us what your Tester does with them (tests them, flags them, or something else), and we'll pass it on to Team 1.

## What Team 4 does

- **If Gitleaks is all you need:** installing it on the demo machine is our step. It needs our lead's approval.
- **We then re-run** the commands above and send you the result.
- **From 15:30:** Govern `main` is frozen.
- **The demo:** Team 1's real Planner with our stand-in Builder and Tester. If your Tester returns pass/fail after the setup, we add it to the live run.
