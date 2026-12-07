# Builder fixtures (from the Build team, Team 2)

Sample result envelopes and check reports the Build team made to use until their agent is operational.
Copied here unchanged. `tests/test_builder_fixtures.py` runs them through OUR checks.

Known gaps, to raise with Team 2 (we handle both on our side, nothing for them to change unless they want to):
- the two `succeeded`/`failed` results list `patch.diff` artifacts, but no `patch.diff` file is in the fixtures
- their check report uses `checks`/`outcome`/`overall_outcome`; our own stand-in uses `commands`/`status`
- error codes are UPPER_CASE here; the Tester's contract uses lowercase (we do not enforce case for the Builder)
- their paths (`src/northpay/...`) are not the Target_Repo's (`app.py`, `tests/`)
