import os
import tempfile

# Keep test runs out of the real project memory: every test run gets its own throwaway memory file.
os.environ.setdefault("NORTHPAY_MEMORY_FILE",
                      os.path.join(tempfile.mkdtemp(prefix="northpay_test_memory_"), "project_memory.jsonl"))