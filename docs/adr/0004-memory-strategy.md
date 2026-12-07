# ADR 0004: Memory strategy: run state in the process, small expiring notes between runs

- Status: **Accepted**
- Date: 2026-12-07
- Deciders: Team 4 (Orchestration and Governance)

## Context
The capstone requires a written memory strategy (short-term run state and long-term project memory: what is
stored, how long, how retrieved, what is forgotten). Our constraints: payments domain (never store secrets or
card data), agents we do not control (a recalled note must not be able to steer them), no budget for extra
infrastructure, and an audit log that must stay append-only.

## Options considered
1. **No memory (stateless runs).** Simplest and safest. But a human who answered "which currency?" must answer
   again on every run, and we cannot show decisions or outcomes over time.
2. **Use the audit log as the memory.** One store, nothing new to build. But the audit log must stay append-only
   and complete, so it cannot forget anything, and mixing "what happened" with "what we choose to remember" makes
   deleting a ticket's notes impossible without breaking the audit trail.
3. **A separate small file of expiring, scrubbed notes (chosen).** Only three kinds of note, each with its own
   retention period, scanned for secrets and injection text before it is written, deletable on request.
4. **A vector database with embeddings (semantic recall).** Powerful for large histories. Rejected for now: it adds
   dependencies and a model call per lookup, results are less predictable and harder to test, and removing one
   ticket's data cleanly is harder. We have a handful of tickets, not thousands of documents.

## Decision
Option 3. Short-term run state stays in the running process, with the audit log as its durable trace (and no
resume after a crash). Long-term memory is `memory.py`: JSON-lines notes of kinds `clarification` (90 days),
`decision` (365 days) and `outcome` (365 days), recalled by ticket id and returned to an agent only as the
Planner's plain-string `clarifications`. Details: `docs/memory-design.md`.

## Consequences
- **Easier:** a human answers a question once; evaluation can read decisions and outcomes; forgetting is real and
  testable (`tests/test_memory.py`); the audit log is untouched.
- **Harder:** memory is another place that could be poisoned, so every write goes through the secret and injection
  checks and every recall is logged. Memory has one more thing to keep consistent with the diagrams.
- **Not covered:** semantic search, concurrent writers, resuming a crashed run. Revisit option 4 if the number of
  tickets or notes grows by an order of magnitude.
