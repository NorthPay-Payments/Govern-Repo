"""The contract schema files (schemas/, made by export_schemas.py): they match contract.py, accept every valid
sample message, and reject the shape-level invalid ones. Rules a schema cannot express stay in contract.py."""
import glob
import json
import os
import unittest

import contract
import export_schemas
from tests import jsonschema_lite

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
REPO_SCHEMAS = export_schemas.SCHEMA_DIR

# Invalid tester samples that the SCHEMA cannot catch because the rule depends on other fields or on state.
# contract.validate_task still rejects every one of them (tested below), so nothing is lost.
PYTHON_ONLY = set()


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def schema(agent, kind):
    return load(os.path.join(REPO_SCHEMAS, f"{agent}.{kind}.schema.json"))


def sample_task(agent):
    spec = {"id": "T1", "title": "Add refunds", "acceptance": ["WHEN refund > captured THE SYSTEM SHALL return 422"]}
    constraints = {"max_iterations": 2, "no_new_dependencies": True, "allowed_paths": ["app.py", "tests/"]}
    budget = {"max_tokens": 4000, "max_seconds": 60}
    return contract.make_task("run-1", "t-1", agent, "NP-101", spec, {"branch": "feature/np-101", "base": "main"},
                              constraints, budget, ticket={"ticket_id": "NP-101", "title": "Add refunds",
                                                           "description": "Partial refunds"})


class SchemaFilesTests(unittest.TestCase):
    def test_the_files_in_the_repo_match_contract_py(self):
        self.assertEqual(export_schemas.differences(), [],
                         "run `python export_schemas.py` (before the freeze) or write an RFC and ADR (after it)")

    def test_there_is_one_task_and_one_result_schema_per_agent(self):
        self.assertEqual(sorted(os.listdir(REPO_SCHEMAS)),
                         sorted(f"{a}.{k}.schema.json" for a in contract.AGENT_TYPES for k in ("task", "result")))

    def test_every_schema_uses_only_keywords_our_checker_understands(self):
        for name, content in export_schemas.build_schemas().items():
            with self.subTest(name=name):
                self.assertEqual(jsonschema_lite.unsupported_keywords(content), set())

    def test_the_version_in_each_schema_is_the_agents_current_version(self):
        for agent, version in contract.CONTRACT_VERSIONS.items():
            for kind in ("task", "result"):
                self.assertEqual(schema(agent, kind)["properties"]["contract_version"]["const"], version)

    def test_a_version_bump_changes_the_schema_so_the_diff_is_visible(self):
        before = export_schemas.render(export_schemas.task_schema("tester"))
        old = dict(contract.CONTRACT_VERSIONS)
        try:
            contract.CONTRACT_VERSIONS["tester"] = "1.0"
            after = export_schemas.render(export_schemas.task_schema("tester"))
        finally:
            contract.CONTRACT_VERSIONS.update(old)
        self.assertNotEqual(before, after)

    def test_check_mode_reports_a_changed_file(self):
        import shutil
        import tempfile
        folder = tempfile.mkdtemp(prefix="schemas_")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        for name in os.listdir(REPO_SCHEMAS):
            shutil.copy(os.path.join(REPO_SCHEMAS, name), folder)
        self.assertEqual(export_schemas.differences(folder), [])
        with open(os.path.join(folder, "tester.task.schema.json"), "a", encoding="utf-8") as f:
            f.write(" ")
        os.remove(os.path.join(folder, "builder.result.schema.json"))
        self.assertEqual(sorted(export_schemas.differences(folder)),
                         ["builder.result.schema.json", "tester.task.schema.json"])


class ValidMessagesTests(unittest.TestCase):
    def test_tasks_built_by_the_contract_pass_their_schema(self):
        for agent in contract.AGENT_TYPES:
            with self.subTest(agent=agent):
                task = sample_task(agent)
                self.assertEqual(jsonschema_lite.validate(task, schema(agent, "task")), [])

    def test_results_built_by_the_contract_pass_their_schema(self):
        for agent in contract.AGENT_TYPES:
            for status in sorted(contract.ALLOWED_STATUSES):
                with self.subTest(agent=agent, status=status):
                    result = contract.make_result(sample_task(agent), status,
                                                  errors=[] if status == "succeeded" else [contract.make_error("x", "y")])
                    self.assertEqual(jsonschema_lite.validate(result, schema(agent, "result")), [])

    def test_the_testers_valid_sample_and_every_output_sample_pass(self):
        valid = load(os.path.join(FIXTURES, "tester", "input", "valid_np101_verify.json"))
        self.assertEqual(jsonschema_lite.validate(valid, schema("tester", "task")), [])
        for path in sorted(glob.glob(os.path.join(FIXTURES, "tester", "output", "*.json"))):
            with self.subTest(sample=os.path.basename(path)):
                self.assertEqual(jsonschema_lite.validate(load(path), schema("tester", "result")), [])

    def test_the_builders_sample_results_pass(self):
        for path in sorted(glob.glob(os.path.join(FIXTURES, "builder", "outputs", "*.json"))):
            with self.subTest(sample=os.path.basename(path)):
                self.assertEqual(jsonschema_lite.validate(load(path), schema("builder", "result")), [])


class InvalidMessagesTests(unittest.TestCase):
    def test_every_invalid_tester_sample_is_rejected_by_the_schema_or_by_python(self):
        for path in sorted(glob.glob(os.path.join(FIXTURES, "tester", "input", "invalid_*.json"))):
            name = os.path.basename(path)
            with self.subTest(sample=name):
                message = load(path)
                by_schema = bool(jsonschema_lite.validate(message, schema("tester", "task")))
                try:
                    contract.validate_task(message)
                    by_python = False
                except contract.ContractError:
                    by_python = True
                self.assertTrue(by_python, f"{name} must be rejected by contract.validate_task")
                if name not in PYTHON_ONLY:
                    self.assertTrue(by_schema, f"{name} should also be rejected by the schema")

    def test_a_blank_title_and_a_path_escape_are_caught_by_the_schema(self):
        task = sample_task("builder")
        task["inputs"]["task_spec"]["title"] = "   "
        self.assertTrue(jsonschema_lite.validate(task, schema("builder", "task")))
        for bad in ("/etc/passwd", "C:\\temp", "..\\x", "a/../b", "a/.."):
            with self.subTest(path=bad):
                task = sample_task("builder")
                task["constraints"]["allowed_paths"] = [bad]
                self.assertTrue(jsonschema_lite.validate(task, schema("builder", "task")))
        task = sample_task("builder")
        task["constraints"]["allowed_paths"] = ["app.py", "tests/", "docs/v1..2/a.md"]
        self.assertEqual(jsonschema_lite.validate(task, schema("builder", "task")), [])

    def test_repair_context_is_builder_only(self):
        for agent in ("planner", "tester"):
            task = sample_task(agent)
            task["inputs"]["repair_context"] = {"attempt": 2, "defects": []}
            with self.subTest(agent=agent):
                self.assertTrue(jsonschema_lite.validate(task, schema(agent, "task")))
        task = sample_task("builder")
        task["inputs"]["repair_context"] = {"attempt": 2, "defects": [{"id": "d1", "severity": "high", "description": "x"}]}
        self.assertEqual(jsonschema_lite.validate(task, schema("builder", "task")), [])
        task["inputs"]["repair_context"]["attempt"] = 4
        self.assertTrue(jsonschema_lite.validate(task, schema("builder", "task")))

    def test_an_unknown_status_an_unknown_field_and_a_wrong_agent_are_rejected(self):
        result = contract.make_result(sample_task("builder"), "failed", errors=[contract.make_error("x", "y")])
        for mutate in (lambda r: r.update(status="maybe"), lambda r: r.update(extra=1),
                       lambda r: r.update(agent="tester"), lambda r: r["metrics"].update(tokens=1.5)):
            broken = json.loads(json.dumps(result))
            mutate(broken)
            self.assertTrue(jsonschema_lite.validate(broken, schema("builder", "result")))

    def test_the_tester_may_only_return_its_known_artifact_kinds(self):
        result = contract.make_result(sample_task("tester"), "failed", errors=[contract.make_error("x", "y")],
                                      artifacts=[{"type": "mystery", "uri": "artifacts/x"}])
        self.assertTrue(jsonschema_lite.validate(result, schema("tester", "result")))


if __name__ == "__main__":
    unittest.main()
