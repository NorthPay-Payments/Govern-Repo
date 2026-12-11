"""The audit log (audit.py): append-only across sessions, unique run ids, a full date and zone on every line."""
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime
from unittest import mock

import audit


class AuditLogTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="audit_test_")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        saved = audit.AUDIT_FILE
        self.addCleanup(setattr, audit, "AUDIT_FILE", saved)
        audit.AUDIT_FILE = os.path.join(self.folder, "audit_log.jsonl")

    def entries(self):
        with open(audit.AUDIT_FILE, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def session(self, tickets):
        """What run_demo.py does in one session: continue the numbering, log, never empty the file."""
        first = audit.next_run_number()
        run_ids = [f"run-{first + i}" for i in range(tickets)]
        for run_id in run_ids:
            audit.log(run_id, "STATE", "CHECKING_TICKET")
            audit.log(run_id, "STATE", "DONE")
        return run_ids

    def quiet(self, fn, *args):
        with mock.patch("sys.stdout", io.StringIO()):
            return fn(*args)

    def test_two_sessions_keep_every_entry_and_never_repeat_a_run_id(self):
        first = self.quiet(self.session, 3)
        second = self.quiet(self.session, 2)
        self.assertEqual(first, ["run-1", "run-2", "run-3"])
        self.assertEqual(second, ["run-4", "run-5"])
        logged = self.entries()
        self.assertEqual(len(logged), 10, "both sessions' lines must still be in the log")
        self.assertEqual(sorted({e["run_id"] for e in logged}), sorted(first + second))

    def test_every_line_has_a_date_and_a_time_zone(self):
        self.quiet(self.session, 2)
        for entry in self.entries():
            with self.subTest(entry=entry):
                moment = datetime.fromisoformat(entry["time"])
                self.assertIsNotNone(moment.tzinfo, "the time must carry its zone")
                self.assertGreaterEqual(moment.year, 2026)

    def test_nothing_in_the_module_empties_the_log(self):
        self.assertFalse(hasattr(audit, "reset"), "the audit log is append-only: no reset()")

    def test_numbering_starts_at_1_and_skips_lines_it_cannot_read(self):
        self.assertEqual(audit.next_run_number(), 1)  # no file yet
        with open(audit.AUDIT_FILE, "w", encoding="utf-8") as f:
            f.write('{"run_id": "run-7", "event": "STATE"}\n')
            f.write("not json\n")
            f.write('{"run_id": "eval-99", "event": "STATE"}\n')
            f.write('{"run_id": "run-12x", "event": "STATE"}\n')
            f.write('["a list, not an entry"]\n')
        self.assertEqual(audit.next_run_number(), 8)

    def test_an_existing_artifacts_folder_is_never_reused(self):
        artifacts = os.path.join(self.folder, "run_artifacts")
        os.makedirs(os.path.join(artifacts, "run-20"))
        os.makedirs(os.path.join(artifacts, "not-a-run"))
        with open(os.path.join(artifacts, "run-30"), "w", encoding="utf-8") as f:
            f.write("a file, not a run folder")
        self.assertEqual(audit.next_run_number(artifacts_dir=artifacts), 21)
        self.assertEqual(audit.next_run_number(artifacts_dir=os.path.join(self.folder, "missing")), 1)


if __name__ == "__main__":
    unittest.main()
