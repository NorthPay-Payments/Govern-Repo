"""AUDIT LOG (manager side). Append-only: we only ever ADD lines. Nothing here truncates or rewrites the file,
so the log keeps every session, and run ids continue from the highest one already used."""
import json
import os
import re
from datetime import datetime

AUDIT_FILE = "audit_log.jsonl"
RUN_ID = re.compile(r"^run-([0-9]+)$")  # the contract's run id pattern (contract.py)


def now():
    """Local time with date and zone, e.g. 2026-12-11T15:30:05-05:00."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _run_numbers_in_log(path):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    run_id = json.loads(line).get("run_id")
                except (ValueError, AttributeError):
                    continue
                match = RUN_ID.match(run_id) if isinstance(run_id, str) else None
                if match:
                    yield int(match.group(1))
    except FileNotFoundError:
        return


def _run_numbers_in_folder(folder):
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        match = RUN_ID.match(name)
        if match and os.path.isdir(os.path.join(folder, name)):
            yield int(match.group(1))


def next_run_number(path=None, artifacts_dir=None):
    """1 + the highest run-N used so far: in the audit log, and in the artifacts folder if one is given
    (so a new run never reuses run_artifacts/run-N). 1 when neither has any."""
    used = list(_run_numbers_in_log(path or AUDIT_FILE))
    if artifacts_dir:
        used += list(_run_numbers_in_folder(artifacts_dir))
    return max(used, default=0) + 1


def log(run_id, event, details=""):
    entry = {"time": now(), "run_id": run_id, "event": event, "details": details}
    with open(AUDIT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"  [log] {event}: {details}")
