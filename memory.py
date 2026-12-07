"""PROJECT MEMORY (manager side): what the system deliberately remembers BETWEEN runs. Design: docs/memory-design.md.

Short-term run state is NOT here: it lives in the running process (`_Run`, `stats`) and its durable trace is the
append-only audit log. This file is the LONG-TERM part: small, expiring, scrubbed notes in a JSON-lines file.

    kind           what it is                                          kept
    clarification  a human's answer to an open question ("Q: .. A: ..")  90 days
    decision       a gate decision: who approved or rejected, and why    365 days
    outcome        how a ticket run ended (for evaluation over time)     365 days

Rules (each one has a test):
  * stored text is DATA: when recalled it goes to agents as plain strings, never as instructions we obey
  * nothing is stored that looks like a secret or card number, or like an injection / unsafe request (we reuse the
    guardrails: a refusal is logged as MEMORY_REFUSED with the reason, never with the text)
  * every note expires; forget_expired() and forget_ticket() really remove it (memory is not the audit log)
  * the audit log stays append-only; only THIS file may be rewritten

Command line (for a human to answer a question the Planner asked, or to tidy up):
    python memory.py answer NP-101 "Which currency?" "USD, the original charge currency" --who alice
    python memory.py show [--ticket NP-101]
    python memory.py forget --expired        |        python memory.py forget --ticket NP-101
"""
import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

from audit import log
from guardrails import SECRET_PATTERNS, check_ticket

KEEP_DAYS = {"clarification": 90, "decision": 365, "outcome": 365}
MAX_TEXT = 500
DEFAULT_LIMIT = 5


def memory_file():
    return os.environ.get("NORTHPAY_MEMORY_FILE", "project_memory.jsonl")


def enabled():
    return os.environ.get("NORTHPAY_MEMORY", "on").strip().lower() != "off"


def _now():
    return datetime.now(timezone.utc)


def _stamp(moment):
    return moment.isoformat(timespec="seconds")


def refusal_reason(text):
    """Why this text must NOT be remembered, or None."""
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(text):
            return f"looks like a secret ({label})"
    unsafe = check_ticket(text)
    if unsafe:
        return f"unsafe or instruction-like text ({unsafe})"
    return None


def remember(kind, ticket_id, text, run_id=None, who=None, now=None):
    """Store one note. Returns the record, or None if memory is off or the text was refused."""
    if not enabled():
        return None
    if kind not in KEEP_DAYS:
        raise ValueError(f"unknown memory kind '{kind}' (allowed: {sorted(KEEP_DAYS)})")
    if not isinstance(text, str) or not text.strip():
        return None
    text = text.strip()
    reason = refusal_reason(text)
    if reason:
        log(run_id or "-", "MEMORY_REFUSED", f"{kind} for {ticket_id}: {reason}")  # the reason, never the text
        return None
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT - 1] + "…"
    moment = now or _now()
    record = {"id": "m-" + uuid.uuid4().hex[:8], "kind": kind, "ticket_id": ticket_id, "text": text,
              "run_id": run_id, "who": who, "created": _stamp(moment),
              "expires": _stamp(moment + timedelta(days=KEEP_DAYS[kind]))}
    with open(memory_file(), "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return record


def _read_all():
    path = memory_file()
    if not os.path.exists(path):
        return []
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                record = json.loads(line)
            except ValueError:
                continue  # a damaged line is skipped, never fatal
            if isinstance(record, dict) and {"kind", "text", "created", "expires"} <= set(record):
                records.append(record)
    return records


def recall(ticket_id=None, kind=None, limit=DEFAULT_LIMIT, now=None):
    """Unexpired notes, newest first, optionally for one ticket and/or one kind."""
    moment = _stamp(now or _now())
    found = [r for r in _read_all()
             if r["expires"] > moment and (ticket_id is None or r.get("ticket_id") == ticket_id)
             and (kind is None or r["kind"] == kind)]
    return sorted(found, key=lambda r: r["created"], reverse=True)[:limit]


def _rewrite(keep):
    path = memory_file()
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as f:
        for record in keep:
            f.write(json.dumps(record) + "\n")
    os.replace(temporary, path)


def forget_expired(now=None):
    """Delete notes past their expiry date. Returns how many were removed."""
    moment = _stamp(now or _now())
    records = _read_all()
    keep = [r for r in records if r["expires"] > moment]
    if len(keep) != len(records):
        _rewrite(keep)
    return len(records) - len(keep)


def forget_ticket(ticket_id):
    """Delete everything remembered about one ticket. Returns how many were removed."""
    records = _read_all()
    keep = [r for r in records if r.get("ticket_id") != ticket_id]
    if len(keep) != len(records):
        _rewrite(keep)
    return len(records) - len(keep)


# --- clarifications: the one kind that is sent back to an agent -------------
def answer_clarification(ticket_id, question, answer, who, run_id=None):
    return remember("clarification", ticket_id, f"Q: {question} A: {answer}", run_id=run_id, who=who)


def recalled_clarifications(ticket_id):
    """Earlier human answers for this ticket, as the plain strings the Planner's `clarifications` field takes."""
    notes = recall(ticket_id, "clarification")
    return [f"{n['text']} (remembered from {n.get('run_id') or 'an earlier run'}, "
            f"answered by {n.get('who') or 'a human'} on {n['created'][:10]})" for n in reversed(notes)]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Look at or tidy the project memory.")
    sub = parser.add_subparsers(dest="command", required=True)
    answer = sub.add_parser("answer", help="record a human's answer to a question")
    answer.add_argument("ticket_id"), answer.add_argument("question"), answer.add_argument("answer")
    answer.add_argument("--who", required=True, help="who is answering (recorded)")
    show = sub.add_parser("show", help="list what is remembered")
    show.add_argument("--ticket")
    forget = sub.add_parser("forget", help="delete notes")
    forget.add_argument("--expired", action="store_true")
    forget.add_argument("--ticket")
    args = parser.parse_args(argv)
    if args.command == "answer":
        record = answer_clarification(args.ticket_id, args.question, args.answer, args.who)
        print(f"remembered {record['id']} (kept until {record['expires'][:10]})" if record
              else "NOT remembered (memory is off, or the text was refused: see MEMORY_REFUSED in audit_log.jsonl)")
        return 0 if record else 1
    if args.command == "show":
        for r in recall(args.ticket, limit=1000):
            print(f"{r['id']} {r['kind']:13} {r.get('ticket_id')} until {r['expires'][:10]}  {r['text']}")
        return 0
    if not (args.expired or args.ticket):
        print("say what to forget: --expired or --ticket NP-101")
        return 2
    removed = (forget_expired() if args.expired else 0) + (forget_ticket(args.ticket) if args.ticket else 0)
    print(f"forgot {removed} note(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
