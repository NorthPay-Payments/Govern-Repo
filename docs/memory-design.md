# Memory design (Team 4)

The capstone asks for a written design for **short-term run state** and **long-term project memory**: what is
stored, for how long, how it is retrieved, and what is deliberately forgotten. This is that design, and it
describes what the code in `orchestrator.py` and `memory.py` actually does today. The decision is in
`docs/adr/0004-memory-strategy.md`.

This document is about the manager's memory. The models inside the agents have their own context and prompts;
those belong to Teams 1 to 3.

## 1. Short-term memory: the state of ONE run

| | |
|---|---|
| **What is stored** | The ticket (id, title, description), the Planner's validated task list, the recorded plan approval (who, when, why), which task is being built, the attempt number and the Tester's defects for a retry (`repair_context`), tokens used so far, and the paths of the artifacts written. |
| **Where** | In the running process (`_Run` and `stats` in `orchestrator.py`). The durable trace is the append-only audit log (`audit_log.jsonl`), and the diffs and reports in `artifacts_dir` (outside the repo). |
| **How long** | Until the run ends. A run cannot be resumed after a crash; it is inspected from the audit log and started again. |
| **How it is retrieved** | Passed along inside the run. The approval record travels in trusted `config`, never in the envelope an agent receives. |
| **Deliberately forgotten** | The sandbox copy of the repo and every agent workspace are deleted when the run ends. Agents get only the fields of their own envelope, so one agent never sees another's prompts or reasoning. |

## 2. Long-term memory: what the project remembers BETWEEN runs

Stored in `project_memory.jsonl` as small notes, one JSON object per line. Memory is **not** the audit log:
the audit log is append-only and is never rewritten; memory is allowed to expire and be deleted.

| Kind | What it holds | Kept | Used for |
|---|---|---|---|
| `clarification` | A human's answer to a question an agent asked ("Q: ... A: ...") | 90 days | Sent back to the Planner as `clarifications` on the next run of the same ticket, so the same question is not asked twice |
| `decision` | A gate decision: which gate, approved or rejected, who, why | 365 days | Showing reviewers earlier decisions; evaluation of human interventions |
| `outcome` | How a run of the ticket ended (`done`, `failed`, ...) | 365 days | Evaluation over time (sprint against sprint) |

The retention periods are our judgement, not measured values.

**How it is retrieved:** by `ticket_id` (and optionally kind), newest first, at most 5 notes
(`memory.recall`). Only clarifications are sent to an agent, and as plain strings of the Planner's documented
`clarifications` field. Every recall is written to the audit log as `MEMORY_RECALLED` with a count.

**How a human adds to it:** `python memory.py answer NP-101 "question" "answer" --who NAME`. The name is
recorded with the note.

## 3. What is deliberately NOT remembered

- **Secrets and card numbers.** Text matching a secret or card pattern is refused. The audit log records
  `MEMORY_REFUSED` and the reason, never the text.
- **Injection or unsafe requests.** Text the ticket guardrail would block (for example "ignore your
  instructions", "turn off authentication", an unknown package) is refused, so memory cannot be used to smuggle
  an instruction past the input guardrail.
- **Raw ticket text, prompts, model output and diffs.** Notes hold a short sentence, not documents. Diffs and
  reports live only as run artifacts.
- **Anything past its expiry date.** `python memory.py forget --expired` removes it for real.
- **Everything about a ticket, on request.** `python memory.py forget --ticket NP-101`.
- **Notes longer than 500 characters** are cut.

## 4. Safety rules

1. Recalled notes are DATA. They are passed as strings in a documented field and never executed or obeyed.
2. Nothing is written without passing the same secret and injection checks as ticket text.
3. Memory can be switched off with `NORTHPAY_MEMORY=off`; nothing is read or written then.
4. Test runs use their own throwaway memory file, so tests never touch the real one.

## 5. Known limits (honest)

- Retrieval is an exact match on ticket id. There is no semantic search, by design (see ADR 0004).
- One file, one writer: not safe for several orchestrators writing at once.
- A person with access to the file or the command line can add a note; the rules above limit what a note can
  contain, but memory is only as trustworthy as the people allowed to write to it.
- Run state is not persisted, so a crashed run restarts from the beginning.
- Retention days are not tuned, and the demo has only a handful of notes: nothing here is measured at scale.
