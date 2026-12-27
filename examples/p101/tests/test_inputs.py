"""Inputs that an outside review got past: shifted rows, other names, dates, sizes, bytes."""
import unittest

from harness.models import AuditUnavailable, ToolCall, Verdict
from harness.planner import RulePlanner
from support import QUESTION, HarnessCase

PLAN = "U11,2031-04,900,2"
HISTORY = "P-101,2031-03-12,5.8,caution,4"


class InputCase(HarnessCase):
    def answer(self):
        return self.build().ask(self.token(), QUESTION)

    def assert_cannot(self, expected: str) -> None:
        answer = self.answer()
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE, answer.reasons)
        self.assertIn(expected, " | ".join(f.text for f in answer.reasons))

    def append(self, name: str, row: str) -> None:
        path = self.data / name
        path.write_text(path.read_text(encoding="utf-8") + row + "\n", encoding="utf-8")

    def restore(self, name: str):
        """Context manager that puts a data file back afterwards."""
        path = self.data / name
        original = path.read_bytes()

        class Restore:
            def __enter__(_):
                return None

            def __exit__(_, *error):
                path.write_bytes(original)

        return Restore()


class CsvShapeTest(InputCase):
    def test_shifted_or_short_rows_fail_the_whole_read(self):
        cases = [(PLAN, "U11,2031-04,1,020,2"), (PLAN, "U11,2031-04,900"),
                 ("U13,2031-05,300,5", "U13,2031-05,1,300,5")]  # another unit's row
        for old, new in cases:
            with self.subTest(new=new), self.restore("production_plan.csv"):
                self.edit_text("production_plan.csv", old, new)
                self.assert_cannot("malformed row")

    def test_bad_header(self):
        for header in ("process_id,month,month,stoppable_days",
                       "process_id,month,,stoppable_days"):
            with self.subTest(header=header), self.restore("production_plan.csv"):
                self.edit_text("production_plan.csv",
                               "process_id,month,planned_output,stoppable_days", header)
                self.assert_cannot("malformed row 1 in production_plan")


class KeyFormatTest(InputCase):
    def test_a_plan_row_with_an_unreadable_key_is_reported_not_skipped(self):
        for row in ("u11,2031-04,900,9", "U11,2031-4,900,9", "U11 ,2031-04,900,9"):
            with self.subTest(row=row), self.restore("production_plan.csv"):
                self.append("production_plan.csv", row)
                self.assert_cannot("unreadable")

    def test_a_long_job_in_the_past_does_not_block_the_decision(self):
        self.append("maintenance.csv", "P-101,2030-05-02,2.0,overhaul,31")
        self.assertEqual(self.answer().verdict, Verdict.CONDITIONAL)


class NameTest(InputCase):
    def test_rows_under_another_name_count(self):
        for name in ("PUMP-101", " pump-101 ", "11P101"):
            with self.subTest(name=name), self.restore("spare_parts.csv"):
                self.append("spare_parts.csv", f"{name},coupling,0,1,60")
                self.assertEqual(self.answer().verdict, Verdict.NOT_FEASIBLE)

    def test_standby_rows_under_another_name_count(self):
        self.edit_text("maintenance.csv", "P-102,2031-03-12,2.1", "11p102,2031-03-12,9.9")
        self.assertEqual(self.answer().verdict, Verdict.NOT_FEASIBLE)

    def test_source_name_only_when_it_differs(self):
        self.append("spare_parts.csv", "PUMP-101,coupling,3,1,60")
        seen = []

        class Spy(RulePlanner):
            def next_calls(self, context, tools, results):
                seen.extend(row for call, r in results if call.tool == "get_spare_parts"
                            for row in r.data)
                return super().next_calls(context, tools, results)

        self.build(planner=Spy()).ask(self.token(), QUESTION)
        by_part = {row["part"]: row for row in seen}
        self.assertEqual({r["equipment_id"] for r in seen}, {"P-101"})
        self.assertEqual(by_part["coupling"]["source_name"], "PUMP-101")

    def test_unregistered_name_is_not_dropped(self):
        self.append("spare_parts.csv", "FEED-PUMP,coupling,0,1,60")
        self.assert_cannot("unregistered equipment name 'FEED-PUMP'")

    def test_one_alias_for_two_equipment_fails_at_load(self):
        self.append("equipment_names.csv", "pump-101,purchasing,K-301")
        with self.assertRaisesRegex(ValueError, "two equipment"):
            self.build()


class DateTest(InputCase):
    def test_arrival_on_the_first_is_too_late(self):
        for lead, expected in ((16, Verdict.CONDITIONAL), (17, Verdict.NOT_FEASIBLE)):
            with self.subTest(lead=lead), self.restore("spare_parts.csv"):
                self.append("spare_parts.csv", f"P-101,coupling,0,1,{lead}")
                self.assertEqual(self.answer().verdict, expected)

    def test_inspection_after_its_own_load(self):
        self.edit_text("maintenance.csv", HISTORY, HISTORY.replace("03-12", "03-15"))
        self.assert_cannot("after the load date 2031-03-14")

    def test_days_must_fit_the_month(self):  # April has 30 days
        for name, old, new, field in (
                ("production_plan.csv", PLAN, "U11,2031-04,900,31", "stoppable_days"),
                ("maintenance.csv", HISTORY, HISTORY[:-1] + "31", "est_days")):
            with self.subTest(field=field), self.restore(name):
                self.edit_text(name, old, new)
                self.assert_cannot(f"{field} is out of range")
        self.edit_text("production_plan.csv", PLAN, "U11,2031-04,900,30")
        self.assertEqual(self.answer().verdict, Verdict.FEASIBLE)

    def test_work_order_duration_is_bounded(self):
        for days, status in ((0, "error"), (32, "error"), (31, "approval_required")):
            args = {"equipment_id": "P-101", "month": "2031-04", "duration_days": days}
            result = self.harness._gateway.call(
                self.identity.lookup("planner"), ToolCall("create_work_order", args),
                ["create_work_order"], "trace")
            self.assertEqual(result.status, status, days)


class SizeTest(InputCase):
    def test_oversized_arguments_are_refused_and_recorded(self):
        nested: list = []
        for _ in range(100_000):
            nested = [nested]
        huge = [10 ** 5000, "x" * 1_000_000, nested]
        bad = [{"equipment_id": value} for value in huge]
        bad += [{"k" * 1_000_000: 1}, {10 ** 5000: 1}]

        class Huge:
            def next_calls(self, context, tools, results):
                if results:
                    return []
                calls = [ToolCall("get_maintenance", args) for args in bad]
                return calls + [ToolCall("t" * 1_000_000, {})]

        answer = self.build(planner=Huge()).ask(self.token(), QUESTION)
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE)
        self.assertLess(len(str(answer)), 20_000)
        entries, chain = self.harness.read_audit(self.token("auditor"))
        self.assertEqual(chain, (True, None))
        self.assertEqual(sum(e["event"].startswith("tool.") for e in entries), 6)
        self.assertLess((self.state / "audit.jsonl").stat().st_size, 20_000)

    def test_planner_failure_is_recorded(self):
        class Broken:
            def next_calls(self, context, tools, results):
                raise RecursionError

        self.build(planner=Broken()).ask(self.token(), QUESTION)
        self.assertIn("planner.failed", self.events())

    def test_huge_request_id_is_capped(self):
        with self.assertRaises(Exception):
            self.harness.review(self.token("manager"), "a" * 1_000_000)
        self.assertLess((self.state / "audit.jsonl").stat().st_size, 5_000)


class AuditTest(InputCase):
    def test_reads_during_approval_name_the_approver(self):
        _, request = self.harness.request_work_order(self.token(), QUESTION)
        before = len(self.events())
        self.harness.approve(self.token("manager"), request.id)
        entries = self.harness.read_audit(self.token("auditor"))[0][before:-1]
        self.assertEqual({e["actor"] for e in entries}, {"manager"})
        reads = [e for e in entries if e["tool"].startswith("get_")]
        self.assertEqual({e["on_behalf_of"] for e in reads}, {"planner"})

    def test_any_byte_change_is_reported(self):
        self.answer()
        path = self.state / "audit.jsonl"
        original = path.read_bytes()
        first, rest = original.split(b"\n", 1)
        edits = {"leading space": b" " + original, "trailing space": first + b" \n" + rest,
                 "duplicate key": first.replace(b'{', b'{"actor":"x",', 1) + b"\n" + rest,
                 "crlf": original.replace(b"\n", b"\r\n"), "no final newline": original[:-1],
                 "blank line": original + b"\n"}
        for name, data in edits.items():
            with self.subTest(name):
                path.write_bytes(data)
                self.assertFalse(self.harness.read_audit(self.token("auditor"))[1][0])
        for data in (original[:-1], original + b"not json\n"):
            path.write_bytes(data)
            with self.assertRaises(AuditUnavailable):
                self.harness._audit.record(trace_id="t", actor="a", event="e")
            self.assertEqual(path.read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
