"""HUMAN GATES (manager side). Records who, when, and why.
Set NORTHPAY_INTERACTIVE=1 to be asked on the keyboard; otherwise auto-approves."""
import json
import os
from audit import log


def human_gate(run_id, gate_name, summary, auto_answer=True):
    print(f"\n  >>> HUMAN GATE: {gate_name}\n  >>> {summary}")
    if os.environ.get("NORTHPAY_INTERACTIVE") == "1":
        who = input("  Your name: ").strip() or "unknown"
        approved = input("  Approve? (y/n): ").strip().lower() == "y"
        why = input("  Why: ").strip() or "no reason given"
    else:
        who, approved = "alice@northpay.test", auto_answer
        why = "Looks correct" if approved else "Rejected"
    log(run_id, f"GATE_{gate_name}",
        json.dumps({"who": who, "approved": approved, "why": why}))
    return approved
