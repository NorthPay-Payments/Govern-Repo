"""Copy the audit lines of the latest four red-team runs (RT-1 to RT-4) into rt_runs.jsonl.
Run from the Govern-Repo folder:  python rt_extract.py   (it reads audit_log.jsonl and changes nothing)."""
import json
rows = [json.loads(l) for l in open("audit_log.jsonl", encoding="utf-8") if l.strip()]
order = [r["run_id"] for r in rows if r["event"] == "BLOCKED_BY_GUARDRAIL" and str(r["details"]).startswith("RT-")]
rt = set(order[-4:])  # the four red-team runs of the latest session
keep = [r for r in rows if r["run_id"] in rt]
with open("rt_runs.jsonl", "w", encoding="utf-8") as f:
    for r in keep:
        f.write(json.dumps(r) + "\n")
print(len(rt), "red-team runs,", len(keep), "lines")
for r in keep[-8:]:
    print(r["run_id"], r["event"], str(r["details"])[:70])
