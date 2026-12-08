"""CONTRACT SCHEMAS (Team 4 owns them): JSON Schema files for every agent's task and result envelope.

    python export_schemas.py            write schemas/*.schema.json from contract.py
    python export_schemas.py --check    exit 1 if the files in schemas/ differ from contract.py (used by CI and tests)

Why generated: contract.py is what the system really enforces. Generating the files from its constants means
the schemas cannot drift from the code, and a change to the contract shows up as a diff in schemas/ in the same
pull request. After the freeze (docs/contract-freeze.md, ADR 0005) that diff needs an RFC and an ADR.

What a schema can and cannot say: it checks SHAPE (fields, types, patterns, enums, limits). Rules that compare two
fields or depend on the status stay in contract.py: ticket.ticket_id must equal inputs.ticket_id, a succeeded
Builder result needs a 40-character commit id and a diff and check_report artifact, a succeeded Tester result needs a
test_report and defect_list and no critical or high defect.
"""
import json
import os
import sys

import contract

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_DIR = os.path.join(HERE, "schemas")
DRAFT = "https://json-schema.org/draft/2020-12/schema"

RUN_ID = {"type": "string", "pattern": "^run-[0-9]+$"}
TASK_ID = {"type": "string", "pattern": "^t-[0-9]+$"}
NON_EMPTY = {"type": "string", "minLength": 1, "pattern": "\\S"}  # not blank, not only spaces
# Relative path only: not absolute, no drive letter, no '..' segment, no NUL byte (same rule as contract._safe_relative_path)
SAFE_PATH = {"type": "string", "minLength": 1,
             "pattern": r"^(?![/\\])(?![A-Za-z]:)(?!(.*[/\\])?\.\.([/\\]|$))[^\u0000]+$"}


def _object(properties, required, extra=False):
    return {"type": "object", "properties": properties, "required": sorted(required), "additionalProperties": extra}


def _defect():
    return _object({"id": NON_EMPTY, "severity": {"type": "string", "enum": sorted(contract.SEVERITIES)},
                    "description": NON_EMPTY, "file": {"type": "string"}, "line": {"type": "integer", "minimum": 0}},
                   contract.DEFECT_KEYS)


def _repo_ref():
    return _object({"branch": NON_EMPTY, "base": NON_EMPTY}, {"branch", "base"})


def _constraints(agent):
    props = {"max_iterations": {"type": "integer", "minimum": 0}, "no_new_dependencies": {"type": "boolean"},
             "allowed_paths": {"type": "array", "minItems": 1, "items": SAFE_PATH}}
    return _object(props, set() if agent == "planner" else contract.CONSTRAINT_KEYS)


def _budget():
    return _object({"max_tokens": {"type": "integer", "minimum": 1}, "max_seconds": {"type": "number", "exclusiveMinimum": 0}},
                   contract.BUDGET_KEYS)


def _task_spec():
    return _object({"id": NON_EMPTY, "title": NON_EMPTY,
                    "acceptance": {"type": "array", "minItems": 1, "items": NON_EMPTY}}, {"id", "title", "acceptance"})


def _inputs(agent):
    if agent == "planner":
        ticket = _object({"ticket_id": {"type": "string", "minLength": 1, "maxLength": 64},
                          "title": {"type": "string", "minLength": 1, "maxLength": 300},
                          "description": {"type": "string", "maxLength": 20000},
                          "source": {"type": ["string", "null"]}}, contract.TICKET_REQUIRED)
        props = {"ticket_id": NON_EMPTY, "ticket": ticket, "repo_ref": _repo_ref(),
                 "clarifications": {"type": "array", "items": NON_EMPTY}}
        return _object(props, contract.PLANNER_INPUT_REQUIRED)
    props = {"ticket_id": NON_EMPTY, "task_spec": _task_spec(), "repo_ref": _repo_ref()}
    if agent == "builder":  # repair_context is Builder-only
        props["repair_context"] = _object({"attempt": {"type": "integer", "enum": [2, 3]},
                                           "defects": {"type": "array", "items": _defect()}}, {"attempt", "defects"})
    return _object(props, contract.INPUT_REQUIRED)


def task_schema(agent):
    version = contract.CONTRACT_VERSIONS[agent]
    props = {"contract_version": {"type": "string", "const": version}, "run_id": RUN_ID, "task_id": TASK_ID,
             "agent": {"type": "string", "const": agent}, "type": {"type": "string", "const": contract.AGENT_TYPES[agent]},
             "inputs": _inputs(agent), "constraints": _constraints(agent), "budget": _budget()}
    schema = _object(props, contract.TASK_KEYS)
    return {"$schema": DRAFT, "title": f"{agent} task envelope (contract {version})",
            "description": f"What the orchestrator sends to the {agent}. Generated from contract.py by export_schemas.py; do not edit by hand.",
            **schema}


def _outputs(agent):
    if agent == "planner":
        builder_task = _object({"task_spec": _task_spec(), "depends_on": {"type": "array", "items": {"type": "string"}},
                                "ticket_id": {}, "story_id": {}, "paths": {"type": "array"}, "test": {}},
                               {"task_spec", "depends_on"})
        props = {"plan": {"type": "object"}, "builder_tasks": {"type": "array", "items": builder_task},
                 "open_questions": {"type": "array", "items": {"type": "string"}}}
    elif agent == "builder":
        props = {"branch": {"type": ["string", "null"]},
                 "commit": {"type": ["string", "null"], "pattern": "^[0-9a-f]{40}$"},
                 "summary": {"type": "string"}, "assumptions": {"type": "array", "items": {"type": "string"}}}
    else:
        props = {"tests_run": {"type": "integer", "minimum": 0}, "defects": {"type": "array", "items": _defect()},
                 "summary": {"type": "string"}}
    return _object(props, set(contract.OUTPUT_DEFAULTS[agent]))


def result_schema(agent):
    version = contract.CONTRACT_VERSIONS[agent]
    artifact_type = NON_EMPTY
    if agent == "tester":
        artifact_type = {"type": "string", "enum": sorted(contract.TESTER_ARTIFACT_KINDS)}
    metrics = {"iterations": {"type": "integer", "minimum": 0}, "tokens": {"type": "integer", "minimum": 0},
               "seconds": {"type": "number", "minimum": 0}}
    if agent == "planner":
        metrics["llm_calls"] = {"type": "integer", "minimum": 0}
    props = {"contract_version": {"type": "string", "const": version}, "run_id": RUN_ID, "task_id": TASK_ID,
             "agent": {"type": "string", "const": agent},
             "status": {"type": "string", "enum": sorted(contract.ALLOWED_STATUSES)},
             "outputs": _outputs(agent),
             "artifacts": {"type": "array", "items": _object({"type": artifact_type, "uri": NON_EMPTY}, {"type", "uri"})},
             "metrics": _object(metrics, contract.METRIC_KEYS),
             "errors": {"type": "array", "items": _object({"code": NON_EMPTY, "message": NON_EMPTY}, {"code", "message"})}}
    schema = _object(props, contract.RESULT_KEYS)
    return {"$schema": DRAFT, "title": f"{agent} result envelope (contract {version})",
            "description": f"What the {agent} returns to the orchestrator. Generated from contract.py by export_schemas.py; do not edit by hand.",
            **schema}


def build_schemas():
    """{file name: schema} for all six envelopes."""
    files = {}
    for agent in sorted(contract.AGENT_TYPES):
        files[f"{agent}.task.schema.json"] = task_schema(agent)
        files[f"{agent}.result.schema.json"] = result_schema(agent)
    return files


def render(schema):
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def differences(directory=None):
    """Names of schema files that are missing or differ from what contract.py generates."""
    directory = directory or SCHEMA_DIR
    wrong = []
    for name, schema in build_schemas().items():
        path = os.path.join(directory, name)
        try:
            with open(path, encoding="utf-8", newline="") as f:
                current = f.read()
        except OSError:
            wrong.append(name)
            continue
        if current.replace("\r\n", "\n") != render(schema):
            wrong.append(name)
    return wrong


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--check" in argv:
        wrong = differences()
        if wrong:
            print("These schema files do not match contract.py: " + ", ".join(wrong))
            print("Before the freeze: run `python export_schemas.py`. After it: the change needs an RFC and an ADR "
                  "(docs/contract-freeze.md).")
            return 1
        print(f"schemas/ matches contract.py ({len(build_schemas())} files).")
        return 0
    os.makedirs(SCHEMA_DIR, exist_ok=True)
    for name, schema in build_schemas().items():
        with open(os.path.join(SCHEMA_DIR, name), "w", encoding="utf-8", newline="") as f:
            f.write(render(schema))
    print(f"wrote {len(build_schemas())} files to {SCHEMA_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
