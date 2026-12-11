# ADR 0002: Talk to each agent in its own language through an adapter, and build the Planner's tasks in a loop

- Status: **Accepted** (Team 4 internal; Teams 1 and 2 are not asked to change anything)
- Date: 2026-12-06
- Deciders: Team 4

## Context
Team 1's Planner uses its own contract (full `ticket`, `plan_ticket`, string-or-object errors, `llm_calls`) and
its "manager format" is an older copy of our `contract.py`. Its output differs from what our manager first
assumed: it returns several tasks in `builder_tasks`, not one `task_spec`. Team 2's Builder and Team 3's Tester
have their own shapes too.

## Options considered
1. **Ask every team to adopt one identical envelope.** Cleanest on paper, but each team has built and tested
   its own schema, and the freeze date is close.
2. **Use the Planner's older "manager format".** It needs no adapter, but it freezes us to an outdated shape
   (no `task_id`, string errors) and loses `clarifications` handling we want.
3. **An adapter per agent on OUR side** that speaks the agent's native format. More code for us, nothing for them.

## Decision
Option 3 for the Planner now (`adapters/planner.py`); the same pattern for the Builder when needed. The adapter is
checked against the Planner's own JSON Schema files, so it can never send them something they would reject.
The manager builds every task in `builder_tasks`, in order, each on top of the previous one, with ONE plan
approval and ONE merge approval for the whole ticket.

## Consequences
- Team 1 changes nothing; if they change their schema, `tests/test_planner_adapter.py` fails and tells us.
- The Planner's suggested `paths` never widen what the Builder may write; only our policy decides.
- A ticket with many tasks takes many Builder and Tester runs; `MAX_TASKS` caps that, and a bigger plan goes
  back to a human.
- The real Planner program is called through `cli_transport`. The unit tests use a stand-in program; Team 1's real
  Planner (`python -m planner.cli`, mock model) has also been run through it, and NP-101 to NP-103 ended `done`
  (README, "The Planner"). On Windows, give the command as `python -m planner.cli` or with forward slashes: a full
  path with backslashes is split POSIX-style and does not start.
