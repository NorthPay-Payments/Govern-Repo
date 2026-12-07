"""The diagrams must agree with the code (the capstone: 'inconsistent diagrams lose points')."""
import os
import re
import unittest

import orchestrator

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIAGRAMS = os.path.join(ROOT, "docs", "diagrams")
FILES = ["dfd-level0.mmd", "dfd-level1.mmd", "architecture-capability-technology.mmd",
         "sequence-np101.mmd", "state-machine.mmd"]


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def flow_labels(text):
    return set(re.findall(r'\|"([^"]+)"\|', text))


class DiagramTests(unittest.TestCase):
    def test_all_five_required_diagrams_exist_with_a_legend_comment(self):
        for name in FILES:
            with self.subTest(name):
                text = read("docs", "diagrams", name)
                self.assertTrue(text.startswith("%%"), "start every diagram with a legend comment")
                self.assertIn("Legend", text)

    def test_state_machine_uses_the_states_the_orchestrator_logs(self):
        code = read("orchestrator.py")
        logged = set(re.findall(r'log\(run_id, "STATE", "([A-Z_]+)"', code))
        logged |= set(re.findall(r'log\(self\.run_id, "STATE", "([A-Z_]+)"', code))
        self.assertTrue({"CHECKING_TICKET", "PLANNING", "WAITING_PLAN_APPROVAL", "BUILDING", "TESTING",
                         "COMMITTING", "WAITING_MERGE_APPROVAL", "DONE", "FAILED_RETRY_LIMIT"} <= logged)
        diagram = read("docs", "diagrams", "state-machine.mmd")
        for state in logged:
            with self.subTest(state):
                self.assertIn(state, diagram)

    def test_state_machine_shows_every_outcome_the_manager_can_return(self):
        code = read("orchestrator.py")
        outcomes = set(re.findall(r'return "([a-z_]+)"', code)) - {"commit", "retry_builder", "human", "stop"}
        diagram = read("docs", "diagrams", "state-machine.mmd")
        self.assertTrue({"failed", "failed_retry_limit", "blocked_by_guardrail",
                         "rejected_at_plan", "rejected_at_merge", "done"} <= outcomes | {"done"})
        for outcome in outcomes | {"done", "needs_clarification"}:
            with self.subTest(outcome):
                self.assertIn(outcome, diagram)

    def test_the_retry_limit_in_the_diagrams_is_the_real_one(self):
        self.assertIn(f"MAX_RETRIES={orchestrator.MAX_RETRIES}", read("docs", "diagrams", "state-machine.mmd"))
        self.assertIn(f"MAX_RETRIES` = {orchestrator.MAX_RETRIES}",
                      read("docs", "adr", "0003-orchestration-pattern-supervisor.md"))

    def test_both_gates_appear_in_the_sequence_diagram(self):
        text = read("docs", "diagrams", "sequence-np101.mmd")
        self.assertIn("GATE 1 PLAN_APPROVAL", text)
        self.assertIn("GATE 2 MERGE_APPROVAL", text)
        self.assertIn("defects_found", text)

    def test_level_1_balances_with_level_0(self):
        """Every flow that touches an outside party at Level 0 must appear at Level 1, and vice versa."""
        outside = ("TA", "HR", "PL", "BU", "TE", "RE", "EV")

        def external_flows(text):
            flows = set()
            for line in text.splitlines():
                m = re.match(r'\s*(\w+)\s*-->\|"([^"]+)"\|\s*(\w+)\s*$', line)
                if m and (m.group(1) in outside or m.group(3) in outside):
                    flows.add((m.group(2), m.group(1) in outside))
            return flows
        level0 = external_flows(read("docs", "diagrams", "dfd-level0.mmd"))
        level1 = external_flows(read("docs", "diagrams", "dfd-level1.mmd"))
        self.assertEqual(level0, level1, "Level 1 and Level 0 must show the same external data flows")

    def test_no_flow_joins_two_stores_or_two_external_entities(self):
        text = read("docs", "diagrams", "dfd-level1.mmd")
        outside = {"TA", "HR", "PL", "BU", "TE", "RE", "EV"}
        stores = {"D1", "D2", "D3", "D4", "D5"}
        for line in text.splitlines():
            m = re.match(r'\s*(\w+)\s*-->\|"[^"]+"\|\s*(\w+)\s*$', line)
            if m:
                a, b = m.groups()
                with self.subTest(line.strip()):
                    self.assertFalse(a in outside and b in outside)
                    self.assertFalse(a in stores and b in stores)
                    self.assertFalse((a in stores and b in outside) or (a in outside and b in stores))

    def test_the_memory_design_matches_the_code(self):
        import memory
        design = read("docs", "memory-design.md")
        adr = read("docs", "adr", "0004-memory-strategy.md")
        for kind, days in memory.KEEP_DAYS.items():
            with self.subTest(kind):
                self.assertIn(f"`{kind}`", design)
                self.assertRegex(design, rf"`{kind}`[^\n]*\| {days} days")
                self.assertIn(f"`{kind}` ({days} days)", adr)
        self.assertIn(str(memory.MAX_TEXT), design)
        self.assertIn("D5", read("docs", "diagrams", "dfd-level1.mmd"))

    def test_the_adr_compares_at_least_two_patterns(self):
        text = read("docs", "adr", "0003-orchestration-pattern-supervisor.md")
        self.assertGreaterEqual(len(re.findall(r"^\d\. \*\*", text, re.MULTILINE)), 2)
        for heading in ("## Context", "## Options considered", "## Decision", "## Consequences"):
            self.assertIn(heading, text)


if __name__ == "__main__":
    unittest.main()