# ADR 0003: Orchestration pattern: a supervisor that runs a sequential pipeline with one bounded feedback loop

- Status: **Accepted**
- Date: 2026-12-07
- Deciders: Team 4 (Orchestration and Governance)

## Context
The capstone (section 5) asks Team 4 to choose and justify one orchestration pattern after comparing at least
two. Our situation:

- Three agents built by three other teams, each with its own contract, framework and release schedule.
- Money-moving domain: every change needs a recorded human plan approval, a recorded merge approval, and an
  audit trail (sections 2 and 5).
- Agents must never trust each other's output. A Builder "succeeded" is not enough; a Tester "failed" must not
  silently become a retry of anything.
- The work has a natural order: plan, then build, then test, then merge. The only legitimate loop is "the Tester
  found defects, so the Builder tries again", and it must be capped.

## Options considered
1. **Supervisor (hierarchical).** One orchestrator calls each agent and decides what happens next. Agents never
   talk to each other. All state, limits and gates live in one place.
   *For:* one place to enforce guardrails and budgets (today: time limits; see Decision); one audit trail; agents stay simple and independent;
   easy to mock any agent. *Against:* the orchestrator is a single point of failure and has the most code.
2. **Sequential pipeline with feedback loops.** A fixed chain (Planner, Builder, Tester) where each agent's
   output is the next one's input, with a back-edge from Tester to Builder.
   *For:* simplest to explain and draw. *Against:* on its own it has no natural home for approval gates,
   budgets and guardrails; each agent would need to know its neighbour.
3. **Shared state (blackboard).** Agents read and write a common store and react to what they see.
   *For:* flexible, good when the order is unknown. *Against:* weak accountability. It is hard to prove who
   changed what and when, and hard to stop an agent acting on another agent's unchecked output.
4. **Decentralized hand-offs.** Agents pass work directly to each other.
   *For:* no central bottleneck. *Against:* guardrails, gates and the audit log would have to be duplicated in
   every agent, built by three different teams. That defeats the point of a governance layer.

## Decision
**Option 1, with the shape of option 2 inside it.** The orchestrator (`orchestrator.py`) is a supervisor: it is the
only component that talks to the agents. The run it drives is a sequential pipeline with exactly one feedback
loop: Plan, human plan gate, then for each task Build, Test (retry Build on `defects_found`, at most
`MAX_RETRIES` = 2 retries, so 3 attempts), Commit, then the human merge gate. Option 3 and option 4 were
rejected because they cannot give us a trustworthy audit trail.

Rules that follow from the decision (enforced in code and covered by tests, except where a rule says otherwise):
- Agents never call each other; they only receive a task envelope and return a result envelope.
- The recorded plan approval travels in trusted config, not in the envelope, so a ticket cannot forge it.
- `needs_clarification` and `blocked_by_guardrail` from ANY agent stop the run and ask a human; the Builder is
  never retried for them. Only `failed` with the Tester's first error code `defects_found` triggers a retry.
  The retry also stops early (`NO_PROGRESS` in the audit log, outcome still `failed_retry_limit`) when the Builder sends back
  exactly the same patch as the attempt before: it was told what is wrong and changed nothing, so another round would only
  spend tokens. Each retry writes one `DEFECT` line per Tester defect (id, severity, file:line, what is wrong).
- Budgets and timeouts are per agent (`AGENT_BUDGETS`; the Tester has 20,000 tokens and 120 seconds, as agreed with
  Team 3). The time limit is enforced (`agent_timeout`). The token budget is sent to the agent, but the manager does
  not yet compare it with the tokens the agent reports: that rule is **not** enforced today.
- The manager, not the Builder or Tester, makes every commit, and never to `main`.

See the state machine, sequence diagram and data flow diagrams in `docs/diagrams/`.

## Consequences
- **Easier:** one audit log with run IDs; one place to add a guardrail; swapping a mock for a real agent is a
  one-line change plus an adapter (ADR 0002).
- **Harder:** the orchestrator carries all the policy, so it is the part that most needs tests and
  review (`tests/test_orchestrator.py` is the largest test file). It is a single point of failure by design; a crash stops the run rather than letting agents continue
  unsupervised.
- **Known limit:** our end result is a reviewed feature branch and a final diff artifact in a sandbox copy of the
  repo. It is not a GitHub pull request; the original repo is never touched.
- **Revisit if:** the agents become long-running services, or tickets arrive faster than one supervisor can handle.
