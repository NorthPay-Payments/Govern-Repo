"""The gates: what a person types (NORTHPAY_INTERACTIVE=1), what happens when nobody can type, and auto mode."""
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import audit
from human_gate import AUTO_WHO, AUTO_WHY, human_gate


class GateLogMixin:
    INTERACTIVE = "1"

    def setUp(self):
        saved = audit.AUDIT_FILE
        self.addCleanup(setattr, audit, "AUDIT_FILE", saved)
        handle, audit.AUDIT_FILE = tempfile.mkstemp(suffix=".jsonl")
        os.close(handle)
        self.addCleanup(os.remove, audit.AUDIT_FILE)
        patcher = mock.patch.dict(os.environ, {"NORTHPAY_INTERACTIVE": self.INTERACTIVE, "NORTHPAY_MEMORY": "off"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def recorded(self):
        with open(audit.AUDIT_FILE, encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
        return [json.loads(e["details"]) for e in lines if e["event"] == "GATE_PLAN_APPROVAL"]


class InteractiveGateTests(GateLogMixin, unittest.TestCase):
    def answer(self, typed):
        with mock.patch("sys.stdin", io.StringIO(typed)), mock.patch("sys.stdout", io.StringIO()):
            return human_gate("run-1", "PLAN_APPROVAL", "2 task(s)")

    def test_y_and_yes_approve(self):
        for word in ("y", "yes", "YES", " Yes "):
            with self.subTest(word=word):
                self.assertTrue(self.answer(f"Dana\n{word}\nplan covers the ticket\n")["approved"])

    def test_anything_else_is_a_rejection(self):
        for word in ("n", "no", "", "yep", "ok"):
            with self.subTest(word=word):
                self.assertFalse(self.answer(f"Dana\n{word}\nnot yet\n")["approved"])

    def test_who_and_why_are_recorded(self):
        decision = self.answer("Dana\ny\nplan covers the ticket\n")
        self.assertEqual((decision["who"], decision["why"]), ("Dana", "plan covers the ticket"))
        self.assertEqual(self.recorded()[-1]["who"], "Dana")

    def test_a_closed_input_is_a_recorded_rejection_not_a_crash(self):
        decision = self.answer("")
        self.assertFalse(decision["approved"])
        self.assertEqual((decision["who"], decision["why"]), ("unknown", "no reason given"))
        self.assertEqual(len(self.recorded()), 1)


class AutoGateTests(GateLogMixin, unittest.TestCase):
    """Without NORTHPAY_INTERACTIVE=1 nobody is asked, so the record must not name a person."""
    INTERACTIVE = "0"

    def auto(self, answer):
        with mock.patch("sys.stdout", io.StringIO()):
            return human_gate("run-1", "PLAN_APPROVAL", "2 task(s)", auto_answer=answer)

    def test_auto_mode_records_that_no_human_decided(self):
        for answer in (True, False):
            with self.subTest(answer=answer):
                decision = self.auto(answer)
                self.assertEqual(decision["approved"], answer)
                self.assertEqual((decision["who"], decision["why"]), (AUTO_WHO, AUTO_WHY))
                recorded = self.recorded()[-1]
                self.assertEqual(recorded["who"], AUTO_WHO)
                self.assertNotIn("@", recorded["who"], "no made-up reviewer address")


if __name__ == "__main__":
    unittest.main()
