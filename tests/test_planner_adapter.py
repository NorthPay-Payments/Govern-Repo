"""The Planner adapter"""
import copy
import json
import os
import shlex
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import orchestrator
from adapters.planner import PlannerAdapter, cli_transport, from_native_result, to_native_task
from agents import planner as fake
from contract import ContractError, make_result, make_task, validate_result
from tests.jsonschema_lite import unsupported_keywords, validate

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIXTURES = os.path.join(HERE, "fixtures", "planner")


def load(*parts):
    with open(os.path.join(FIXTURES, *parts), encoding="utf-8") as f:
        return json.load(f)


TASK_SCHEMA = load("schemas", "task_envelope.v0.1.schema.json")
RESULT_SCHEMA = load("schemas", "result_envelope.v0.1.schema.json")
TICKET = {"ticket_id": "NP-101", "title": "Add partial refunds",
          "description": "Merchants need to refund part of a captured payment.", "source": "product"}
REF = {"branch": "feature/np-101", "base": "main"}
CONSTRAINTS = {"max_iterations": 3, "no_new_dependencies": True, "allowed_paths": ["app.py", "tests/"]}
BUDGET = {"max_tokens": 4000, "max_seconds": 60}


def canonical(ticket=TICKET, constraints=CONSTRAINTS, clarifications=None, run="run-1", task="t-1"):
    return make_task(run, task, "planner", ticket["ticket_id"], None, REF, constraints, BUDGET,
                     ticket=ticket, clarifications=clarifications)


def native_answer(behavior, ticket=TICKET, clarifications=None):
    task = canonical(ticket, clarifications=clarifications)
    native_task = to_native_task(task, "/some/repo", {"approved_dependencies": ["pydantic"]})
    return task, fake.run_native(native_task, behavior=behavior)


class CheckerSanityTests(unittest.TestCase):
    """Is our little schema checker good enough to trust? Test it on THEIR files."""

    def test_the_checker_understands_every_keyword_their_schemas_use(self):
        self.assertEqual(unsupported_keywords(TASK_SCHEMA), set())
        self.assertEqual(unsupported_keywords(RESULT_SCHEMA), set())

    def test_their_own_sample_task_is_valid(self):
        self.assertEqual(validate(load("np-101.task.json"), TASK_SCHEMA), [])

    def test_it_catches_the_kinds_of_mistakes_their_schema_forbids(self):
        for label, mutate in {
            "an unknown field": lambda t: t.update(attempt=1),
            "the wrong type": lambda t: t.update(type="create_plan"),
            "a missing ticket": lambda t: t["inputs"].pop("ticket"),
            "a ticket with an unknown field": lambda t: t["inputs"]["ticket"].update(task_spec={}),
            "max_iterations out of range": lambda t: t["constraints"].update(max_iterations=9),
            "a zero budget": lambda t: t["budget"].update(max_tokens=0),
        }.items():
            with self.subTest(label):
                sample = copy.deepcopy(load("np-101.task.json"))
                mutate(sample)
                self.assertNotEqual(validate(sample, TASK_SCHEMA), [])


class ToNativeTests(unittest.TestCase):
    def test_what_we_send_is_valid_under_their_schema(self):
        for config in ({}, {"approved_dependencies": ["pydantic", "requests"]}):
            with self.subTest(config=config):
                native = to_native_task(canonical(), "/some/repo", config)
                self.assertEqual(validate(native, TASK_SCHEMA), [])

    def test_the_ticket_text_travels_only_as_ticket_data(self):
        native = to_native_task(canonical(), "/some/repo", {})
        self.assertEqual(native["inputs"]["ticket"], TICKET)
        elsewhere = json.dumps({k: v for k, v in native.items() if k != "inputs"})
        self.assertNotIn(TICKET["description"], elsewhere)
        self.assertNotIn(TICKET["description"], json.dumps(native["inputs"]["repo_ref"]))

    def test_clarifications_are_forwarded_when_there_are_any(self):
        with_answers = to_native_task(canonical(clarifications=["Use USD."]), "/r", {})
        self.assertEqual(with_answers["inputs"]["clarifications"], ["Use USD."])
        self.assertNotIn("clarifications", to_native_task(canonical(), "/r", {})["inputs"])

    def test_max_iterations_is_squeezed_into_their_range_of_1_to_5(self):
        for ours, theirs in ((0, 1), (3, 3), (9, 5)):
            native = to_native_task(canonical(constraints={**CONSTRAINTS, "max_iterations": ours}), "/r", {})
            self.assertEqual(native["constraints"]["max_iterations"], theirs)
            self.assertEqual(validate(native, TASK_SCHEMA), [])

    def test_the_repo_is_a_read_only_path_and_our_work_branch_is_not_sent(self):
        native = to_native_task(canonical(), "/some/repo", {})
        self.assertEqual(native["inputs"]["repo_ref"], {"path": "/some/repo", "branch": "main"})

    def test_the_planner_may_read_but_our_write_policy_is_not_leaked_into_its_constraints(self):
        constraints = to_native_task(canonical(), "/r", {})["constraints"]
        self.assertNotIn("allowed_paths", constraints)
        self.assertNotIn("no_new_dependencies", constraints)

    def test_a_bad_standard_task_never_reaches_the_planner(self):
        with self.assertRaises(ContractError):
            canonical(ticket={"ticket_id": "NP-101", "title": ""})
        called = []
        adapter = PlannerAdapter(lambda native, **kw: called.append(native))
        task = canonical()
        task["inputs"]["ticket"]["title"] = ""
        with self.assertRaises(ContractError):
            adapter.run(task, "/r", {})
        self.assertEqual(called, [])


class FromNativeTests(unittest.TestCase):
    def test_every_answer_our_fake_gives_is_valid_under_their_result_schema(self):
        for behavior in ("normal", "recorded", "ambiguous", "blocked"):
            with self.subTest(behavior):
                _, native = native_answer(behavior)
                self.assertEqual(validate(native, RESULT_SCHEMA), [])
        _, failed = native_answer("recorded", ticket={"ticket_id": "XX-9", "title": "no recording"})
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(validate(failed, RESULT_SCHEMA), [])

    def test_the_fake_rejects_what_their_schema_forbids_like_the_real_one(self):
        task = canonical()
        native = to_native_task(task, "/r", {})
        native["attempt"] = 1
        self.assertEqual(fake.run_native(native)["errors"][0]["code"], "INVALID_ENVELOPE")

    def test_a_normal_answer_becomes_a_valid_standard_result(self):
        task, native = native_answer("normal")
        result = from_native_result(native, task)
        self.assertTrue(validate_result(result, task))
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual([t["task_spec"]["id"] for t in result["outputs"]["builder_tasks"]],
                         ["NP-101-T1", "NP-101-T2"])
        self.assertEqual(result["contract_version"], task["contract_version"])

    def test_all_recorded_tasks_from_team_1_are_valid_builder_tasks_in_a_valid_order(self):
        total = 0
        for number in range(101, 107):
            with self.subTest(ticket=f"NP-{number}"):
                ticket = {"ticket_id": f"NP-{number}", "title": f"Ticket {number}"}
                task, native = native_answer("recorded", ticket)
                result = from_native_result(native, task)
                tasks = result["outputs"]["builder_tasks"]
                self.assertTrue(tasks)
                self.assertEqual(orchestrator.plan_problems(tasks), [])
                total += len(tasks)
        self.assertEqual(total, 24)

    def test_codes_become_lowercase_and_empty_error_lists_get_an_explanation(self):
        task, native = native_answer("ambiguous")
        result = from_native_result(native, task)
        self.assertEqual((result["status"], result["errors"][0]["code"]),
                         ("needs_clarification", "needs_clarification"))
        self.assertIn("Which currency", result["errors"][0]["message"])
        task, native = native_answer("blocked")
        result = from_native_result(native, task)
        self.assertEqual(result["status"], "blocked_by_guardrail")
        self.assertIn("guardrail", result["errors"][0]["message"])
        task, native = native_answer("recorded", {"ticket_id": "XX-9", "title": "no recording"})
        self.assertEqual(from_native_result(native, task)["errors"][0]["code"], "plan_invalid")

    def test_the_older_string_error_format_is_understood_too(self):
        task, native = native_answer("normal")
        native.update(status="failed", errors=["PLAN_INVALID: the plan is wrong"])
        error = from_native_result(native, task)["errors"][0]
        self.assertEqual(error, {"code": "plan_invalid", "message": "the plan is wrong"})

    def test_llm_calls_are_kept_for_the_planner_only(self):
        task, native = native_answer("normal")
        native["metrics"]["llm_calls"] = 3
        result = from_native_result(native, task)
        self.assertEqual(result["metrics"]["llm_calls"], 3)
        self.assertTrue(validate_result(result, task))
        tester_task = make_task("run-1", "t-2", "tester", "NP-101",
                                {"id": "T", "title": "t", "acceptance": ["a"]}, REF, CONSTRAINTS, BUDGET)
        bad = make_result(tester_task, "failed", errors=[{"code": "x", "message": "y"}],
                          metrics={"llm_calls": 1})
        with self.assertRaises(ContractError):
            validate_result(bad, tester_task)

    def test_an_answer_for_a_different_task_is_refused(self):
        task, native = native_answer("normal")
        native["task_id"] = "t-99"
        with self.assertRaises(ContractError):
            from_native_result(native, task)

    def test_garbage_is_refused_not_trusted(self):
        task, native = native_answer("normal")
        for label, mutate in {
            "an unknown status": lambda r: r.update(status="maybe"),
            "no status": lambda r: r.pop("status"),
            "outputs that are not an object": lambda r: r.update(outputs=[1, 2]),
            "questions that are not a list": lambda r: r["outputs"].update(open_questions=5),
            "metrics that are not numbers": lambda r: r.update(metrics={"tokens": "lots"}),
        }.items():
            with self.subTest(label):
                broken = copy.deepcopy(native)
                mutate(broken)
                with self.assertRaises(ContractError):
                    from_native_result(broken, task)
        for not_an_object in (None, "text", [1]):
            with self.assertRaises(ContractError):
                from_native_result(not_an_object, task)


class AdapterRunTests(unittest.TestCase):
    def setUp(self):
        self.reports = tempfile.mkdtemp(prefix="planner_reports_")

    def tearDown(self):
        shutil.rmtree(self.reports, ignore_errors=True)

    def run_adapter(self, behavior=None, clarifications=None):
        task = canonical(clarifications=clarifications)
        result = PlannerAdapter(fake.run_native).run(
            task, "/some/repo", {"artifacts_dir": self.reports}, behavior=behavior)
        return task, result

    def test_nothing_the_planner_sent_is_lost(self):
        task, result = self.run_adapter("blocked")
        uri = next(a["uri"] for a in result["artifacts"] if a["type"] == "native_result")
        with open(os.path.join(self.reports, uri), encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved["outputs"]["guardrail_findings"][0]["rule"], "RT-4")
        self.assertTrue(saved["outputs"]["escalate_to_human"])
        self.assertTrue(validate_result(result, task))

    def test_clarifications_turn_a_question_into_a_plan(self):
        _, asked = self.run_adapter("ambiguous")
        self.assertEqual(asked["status"], "needs_clarification")
        _, answered = self.run_adapter("ambiguous", clarifications=["Use the original currency."])
        self.assertEqual(answered["status"], "succeeded")


class CliTransportTests(unittest.TestCase):
    """The real Planner is a separate program. This stands in for it, to test OUR side of that call."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="planner_cli_")
        self.argv_file = os.path.join(self.tmp, "argv.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def stand_in(self, behavior="normal", print_json=True):
        script = os.path.join(self.tmp, "fake_planner_program.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(f'''import json, sys
sys.path.insert(0, {ROOT!r})
from agents.planner import run_native
args = sys.argv[1:]
json.dump(args, open({self.argv_file!r}, "w"))
task = json.load(open(args[args.index("run") + 1]))
result = run_native(task, behavior={behavior!r})
{"print(json.dumps(result))" if print_json else "print('not json')"}
sys.exit(1 if result["status"] == "failed" else 0)
''')
        return f"{shlex.quote(sys.executable)} {shlex.quote(script)}"

    def test_the_command_line_is_the_one_their_cli_documents(self):
        transport = cli_transport(self.stand_in(), llm="mock")
        transport(to_native_task(canonical(), "/r", {}), artifacts_dir="/reports")
        with open(self.argv_file) as f:
            args = json.load(f)
        self.assertEqual(args[:4], ["--llm", "mock", "--artifacts", "/reports"])
        self.assertEqual((args[4], args[6:]), ("run", ["--format", "json"]))

    def test_the_whole_adapter_works_through_a_separate_program(self):
        task = canonical()
        result = PlannerAdapter(cli_transport(self.stand_in())).run(task, "/r", {})
        self.assertTrue(validate_result(result, task))
        self.assertEqual(len(result["outputs"]["builder_tasks"]), 2)

    def test_a_failed_result_still_comes_back_even_though_the_program_exits_with_1(self):
        transport = cli_transport(self.stand_in(behavior="recorded"))
        native_task = to_native_task(canonical({"ticket_id": "XX-9", "title": "no recording"}), "/r", {})
        self.assertEqual(transport(native_task)["status"], "failed")

    def test_output_that_is_not_json_is_a_contract_error(self):
        transport = cli_transport(self.stand_in(print_json=False))
        with self.assertRaises(ContractError):
            transport(to_native_task(canonical(), "/r", {}))

    def test_a_command_that_cannot_start_is_an_error_not_a_hang(self):
        transport = cli_transport("this-program-does-not-exist-anywhere")
        with self.assertRaises(OSError):
            transport(to_native_task(canonical(), "/r", {}))

    def test_an_environment_variable_picks_the_real_program_over_the_fake(self):
        self.assertIs(orchestrator._planner_agent().__self__.call_native, fake.run_native)
        with mock.patch.dict(os.environ, {"NORTHPAY_PLANNER_COMMAND": self.stand_in()}):
            chosen = orchestrator._planner_agent().__self__.call_native
        self.assertIsNot(chosen, fake.run_native)


if __name__ == "__main__":
    unittest.main()
