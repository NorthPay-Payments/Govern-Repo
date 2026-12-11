"""HUMAN GATES (manager side). Records who, when, and why, and returns the decision.
Set NORTHPAY_INTERACTIVE=1 to be asked on the keyboard; otherwise auto-approves."""
import json
import os
from datetime import datetime, timezone
from audit import log
import memory

AUTO_WHO = "auto-approve (no human)"
AUTO_WHY = "auto mode: no human was asked"


def _ask(prompt):
    """One answer from the keyboard. A closed input (EOF) counts as no answer, so the gate rejects."""
    try:
        return input(prompt).strip()
    except EOFError:
        return ""


def human_gate(run_id, gate_name, summary, auto_answer=True, ticket_id=None):
    print(f"\n  >>> HUMAN GATE: {gate_name}\n  >>> {summary}")
    if os.environ.get("NORTHPAY_INTERACTIVE") == "1":
        who = _ask("  Your name: ") or "unknown"
        approved = _ask("  Approve? (y/n): ").lower() in ("y", "yes")
        why = _ask("  Why: ") or "no reason given"
    else:  # auto mode: no person is asked, and the record says so instead of naming a made-up reviewer
        who, approved, why = AUTO_WHO, auto_answer, AUTO_WHY
    decision = {"approved": approved, "who": who, "why": why,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    log(run_id, f"GATE_{gate_name}", json.dumps(decision))
    if ticket_id:  # the long-term note: who decided, and why (the audit log above stays the full record)
        memory.remember("decision", ticket_id, f"{gate_name} {'approved' if approved else 'rejected'}: {why}",
                        run_id=run_id, who=who)
    return decision