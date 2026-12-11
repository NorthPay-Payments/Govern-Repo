# To Team 2 (Builder): what blocks the live run on Dec 11

From Team 4 (Orchestration & Governance), Dec 11 2026. Final version. Contact: Anthony Dominguez, Team 4 lead.

## Short version

For the demo, our manager runs each ticket through three agents: Team 1's Planner, your Builder and Team 3's Tester. We ran it this morning with your Builder on its own **mock** model, on Windows with Python 3.11, against the class target (`Target_Repo`).
- **Your Builder stops on all three golden tickets.**
- Every result it returned followed the shared contract, and nothing crashed. What's left is the mock fixtures and Windows handling, not the contract. **No contract change is asked for.**

**Proposed deadline:** fixes on your `main` by **14:00 EST**, so we can re-run before our 15:30 code cut-off.
- If they can't land by then, we demo with our stand-in Builder and show this run as an integration finding. That's fine too; just tell us which way it will go.
- If your `main` moves past `8560146` before then, tell us the commit.

Commits we tested:

| Team 4 Govern | Team 1 Plan | Team 2 Build | Team 3 Test | Target |
|---|---|---|---|---|
| `c2f1221` (`main`) | `6fa4196` | `8560146` | `7031ae0` | `5ab3bdd` |

## How to reproduce it (10 minutes)

1. Make a fresh Python 3.11 virtual environment.
2. Install your package with `pip install -e .`.
3. Get Team 4's Govern repo at `c2f1221`. It needs only the standard library.
4. Run these from an empty folder:

```bash
export NORTHPAY_ARTIFACTS_DIR="$PWD/art" LLM_MODE=mock NORTHPAY_BUILDER_LLM=mock PLANNER_LLM=mock NORTHPAY_PLANNER_LLM=mock TESTER_LLM=mock
unset GEMINI_API_KEY LLM_API_KEY                   # mock models only
python <govern>/check_real_builder.py <target>     # should end "RESULT: ALL CHECKS PASSED"
NORTHPAY_BUILDER=real python <govern>/run_demo.py <target>   # your Builder, our stand-in Planner and Tester
```

`check_real_builder.py` prints a report addressed to your team. It never changes the target; it works on copies.

## 1. The mock model only knows a different repo layout (blocks the demo)

| Ticket | Result |
|---|---|
| NP-101 | `GUARDRAIL_PATH_VIOLATION`: "Modified paths are outside allowed_paths: src/northpay/refunds.py; allowed_paths: ['app.py', 'tests/']" |
| NP-102 | `GUARDRAIL_DIFF_VIOLATION`: "The final Git diff is empty; refusing to finalize a no-op implementation." |
| NP-103 | same as NP-102 |

The mock diff in `src/builder_agent/llm_client.py` (around line 74) writes `src/northpay/refunds.py`, but the class target has only `app.py` and `tests/`. Your own guardrail blocks it, correctly.

**Ask:** make the mock model produce a patch for the class target for NP-101..103. For example, a fixture that edits `app.py` and adds a test under `tests/`, against `Target_Repo` at `5ab3bdd`.

**Useful input from Team 1:** they sent new plans for NP-101..103 that use exactly that layout. Every task touches `app.py` plus one new test file, e.g. `tests/test_np101_refunds.py`, with 2 tasks per ticket. We ran them with your current Builder and the result was unchanged, because the mock model ignores the plan. They can still serve as the shape for your fixtures. Team 1 warns that on NP-101 a Builder may deliver everything in task 1, leaving task 2 with an empty diff.

## 2. Patches fail on Windows (blocks the demo on our machine)

`check_real_builder` check B hands a valid patch to your sandbox, and it fails:
```
builder_failed: error: patch failed: app.py:117
error: app.py: patch does not apply
```
- It fails on both a CRLF and an LF copy of the target.
- **Our reading:** `_git()` (`src/builder_agent/sandbox.py`, around line 241) and `_patch_paths()` (around line 558) pass the patch to git as `input=..., text=True`. On Windows, text mode rewrites `\n` as `\r\n`, so the patch no longer matches the file.
- Line 522 already sends bytes (`input=input_bytes`), and that call works.

**Ask:**
- pass patch input to git as bytes on those calls (encode the text, and drop `text=True`);
- keep exported patches LF.

We hit the same bug in our own code and fixed it in Govern PR #7, if a reference helps.

## 3. Schemas are found only from a source checkout (low effort; please check)

`src/builder_agent/contracts.py:13` looks for schemas at `Path(__file__).resolve().parents[2] / "schemas"`.
- That works with `pip install -e .`, which is how we ran it.
- From a normal `pip install`, our reading is that the folder won't be there. We didn't run that case.

**Ask:** either ship `schemas/` as package data, or say in the README that an editable install is required.

## No action for the demo

Your task schema requires `task_spec.description`, and Team 4's builder schema doesn't allow it. Our adapter bridges the difference, so the live run isn't affected. Aligning the two schemas is a contract change, so it goes through the RFC process after the demo.

## What Team 4 does

- **If you send a new commit before 14:00:** we re-run the commands above and reply with the result.
- **From 15:30:** Govern `main` is frozen.
- **The demo:** Team 1's real Planner with our stand-in Builder and Tester. If your fixes land and the re-run passes, we add your Builder to the live run.
