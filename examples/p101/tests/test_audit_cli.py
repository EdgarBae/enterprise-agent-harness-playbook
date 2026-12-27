"""Audit chain, secrets in the log, knowledge helpers and the command line."""
import json
import re
import subprocess
import sys
import unittest
from datetime import date

from harness.models import NotPermitted
from harness.verification import next_month
from harness.wiring import ROOT
from support import QUESTION, HarnessCase


class AuditTest(HarnessCase):
    def test_only_the_auditor_reads_the_log(self):
        self.harness.ask(self.token(), QUESTION)
        with self.assertRaises(NotPermitted):
            self.harness.read_audit(self.token())
        entries, chain = self.harness.read_audit(self.token("auditor"))
        self.assertEqual(chain, (True, None))
        self.assertEqual([e["seq"] for e in entries], list(range(1, len(entries) + 1)))

    def test_tampering_is_detected(self):
        self.harness.ask(self.token(), QUESTION)
        path = self.state / "audit.jsonl"
        original = path.read_text(encoding="utf-8").splitlines()
        edited = [original[0], original[1].replace('"planner"', '"manager"'), *original[2:]]
        for lines, bad in ((edited, 2), (original[:1] + original[2:], 2),
                           ([original[0], "not json"], 2)):
            path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            self.assertEqual(self.harness.read_audit(self.token("auditor"))[1], (False, bad))

    def test_no_token_in_the_log(self):
        tokens = [self.token(), self.token("manager"), self.token("former_employee")]
        _, request = self.harness.request_work_order(tokens[0], QUESTION)
        self.harness.approve(tokens[1], request.id)
        with self.assertRaises(Exception):
            self.harness.ask(tokens[2], QUESTION)
        log = (self.state / "audit.jsonl").read_text(encoding="utf-8")
        self.assertIn("auth.rejected", log)
        for token in tokens:
            for part in token.split("."):
                self.assertNotIn(part, log)


class HelperTest(HarnessCase):
    def test_next_month_over_year_end(self):
        self.assertEqual(next_month(date(2031, 12, 31)), date(2032, 1, 1))
        self.assertEqual(next_month(date(2031, 1, 31)), date(2031, 2, 1))

    def test_aliases_match_whole_names_only(self):
        for name in ("P-101", "p101", "11P101", "PUMP-101"):
            question = QUESTION.replace("P-101", name)
            self.assertIn("= P-101", " ".join(self.harness.ask(self.token(), question).steps))
        answer = self.harness.ask(self.token(), QUESTION.replace("P-101", "P-1010"))
        self.assertEqual(answer.reasons[0].text, "unknown equipment P-1010")


class CliTest(HarnessCase):
    def cli(self, *args):
        command = [sys.executable, "-B", str(ROOT / "run.py"), "--state-dir", str(self.state)]
        return subprocess.run([*command, *args], capture_output=True, encoding="utf-8",
                              timeout=30)

    def test_ask_as_json(self):
        done = self.cli("ask", "--user", "planner", "--json", QUESTION)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["verdict"], "CONDITIONAL")

    def test_request_has_no_as_of(self):
        done = self.cli("request", "--user", "planner", "--as-of", "2031-03-01", QUESTION)
        self.assertEqual(done.returncode, 2)
        self.assertIn("unrecognized arguments", done.stderr)
        self.assertFalse((self.state / "approvals.json").exists())

    def test_broken_chain_exits_1(self):
        self.cli("ask", "--user", "planner", QUESTION)
        path = self.state / "audit.jsonl"
        path.write_text(path.read_text(encoding="utf-8").replace('"planner"', '"manager"', 1),
                        encoding="utf-8")
        done = self.cli("audit", "--user", "auditor")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Chain: BROKEN at record 1", done.stdout)

    def test_request_approve_audit(self):
        made = self.cli("request", "--user", "planner", QUESTION)
        request_id = re.search(r"apr-[0-9a-f]+", made.stdout).group()
        own = self.cli("approve", "--user", "planner", request_id)
        self.assertEqual(own.returncode, 2)
        self.assertEqual(len(own.stderr.strip().splitlines()), 1)
        shown = self.cli("review", "--user", "manager", request_id)
        self.assertIn('"duration_days": 4', shown.stdout)
        self.assertEqual(self.cli("approve", "--user", "manager", request_id).returncode, 0)
        self.assertEqual(self.cli("approve", "--user", "manager", request_id).returncode, 2)
        self.assertIn("Chain: intact", self.cli("audit", "--user", "auditor").stdout)

    def test_refusals_exit_2_without_traceback(self):
        for args in (("ask", "--user", "nobody", QUESTION), ("audit", "--user", "planner"),
                     ("reject", "--user", "manager", "apr-none", "--reason", "x")):
            done = self.cli(*args)
            self.assertEqual(done.returncode, 2)
            self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
