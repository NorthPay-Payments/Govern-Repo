# Team 1 (Planner) schemas and sample message

Copied from Team 1's repo: `schemas/task_envelope.v0.1.schema.json`, `schemas/result_envelope.v0.1.schema.json`
and `fixtures/envelopes/np-101.task.json`. `tests/test_planner_adapter.py` checks, with a small JSON-Schema
checker (tests/jsonschema_lite.py), that everything OUR adapter sends is valid under THEIR schema, so the Planner
never has to change for us. To refresh, copy the same three files again and run the tests.
