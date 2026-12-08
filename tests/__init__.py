"""Tests must not depend on the shell they run in. A leftover NORTHPAY_PLANNER_COMMAND (or
NORTHPAY_TESTER=real, ...) would swap the stand-in agents for real ones before the orchestrator is
imported, so clear every NORTHPAY_* switch first. Tests that need one set it themselves."""
import os
import tempfile

for _name in [n for n in os.environ if n.startswith("NORTHPAY_")]:
    del os.environ[_name]

# Keep test runs out of the real project memory: every test run gets its own throwaway memory file.
os.environ["NORTHPAY_MEMORY_FILE"] = os.path.join(
    tempfile.mkdtemp(prefix="northpay_test_memory_"), "project_memory.jsonl")