
"""AUDIT LOG (manager side). Append-only: we only ever ADD lines."""
import json
import time
 
AUDIT_FILE = "audit_log.jsonl"
 
 
def reset():
    open(AUDIT_FILE, "w").close()
 
 
def log(run_id, event, details=""):
    entry = {"time": time.strftime("%H:%M:%S"), "run_id": run_id,
             "event": event, "details": details}
    with open(AUDIT_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"  [log] {event}: {details}")
 