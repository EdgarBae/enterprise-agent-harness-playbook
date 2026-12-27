"""Values are checked before they are used, and evidence only reaches those allowed to see it."""
import json
import unittest
from unittest import mock

from harness.models import (AuthenticationError, NotPermitted, RequestStateError, ToolResult,
                            Verdict, digest)
from harness.providers import CsvProvider, WorkOrderProvider
from support import QUESTION, HarnessCase

HISTORY = "P-101,2031-03-12,5.8,caution,4"
STANDBY = "P-102,2031-03-12,2.1,normal,3"
PLAN = "U11,2031-04,900,2"
PARTS = "PUMP-101,bearing,4,2,21"

BAD_VALUES = [  # file, row, replacement, expected reason
    ("production_plan", PLAN, f"{PLAN}\nU11,2031-04,900,20", "one production plan row, got 2"),
    ("spare_parts", PARTS, f"{PARTS}\nP-101,Bearing ,0,9,90", "duplicate part rows"),
    ("maintenance", HISTORY, f"{HISTORY}\nP-101,2031-03-12,1.0,normal,4",
     "different records dated 2031-03-12"),
    ("maintenance", HISTORY, HISTORY[:-1] + "0", "est_days is out of range"),
    ("maintenance", "3.9,watch,4", "3.9,watch,0", "est_days is out of range"),
    ("maintenance", "5.8", "nan", "vibration_mm_s is out of range"),
    ("maintenance", "5.8", "inf", "vibration_mm_s is out of range"),
    ("maintenance", "5.8", "-1", "vibration_mm_s is out of range"),
    ("maintenance", "2.1,normal", "nan,normal", "standby P-102 maintenance history: vibration"),
    ("maintenance", "5.8,caution", "5.8,", "required field missing or unreadable"),
    ("production_plan", PLAN, "U11,2031-04,900,-1", "stoppable_days is out of range"),
    ("production_plan", PLAN, "U11,2031-04,900,32", "stoppable_days is out of range"),
    ("spare_parts", PARTS, "PUMP-101,bearing,-1,2,21", "stock is out of range"),
    ("spare_parts", PARTS, "PUMP-101,bearing,4,0,21", "required_qty is out of range"),
    ("spare_parts", PARTS, "PUMP-101,bearing,4,2,-1", "lead_time_days is out of range"),
    ("spare_parts", PARTS, "PUMP-101,,4,2,21", "required field missing or unreadable"),
]


class ValueTest(HarnessCase):
    def answer(self):
        return self.harness.ask(self.token(), QUESTION)

    def reasons(self) -> str:
        answer = self.answer()
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE, answer.reasons)
        return " | ".join(f.text for f in answer.reasons)

    def test_bad_values(self):
        for name, old, new, expected in BAD_VALUES:
            original = (self.data / f"{name}.csv").read_text(encoding="utf-8")
            with self.subTest(new=new):
                self.edit_text(f"{name}.csv", old, new)
                reasons = self.reasons()
                self.assertIn(expected, reasons)
                self.assertNotIn("planner failed", reasons)
            (self.data / f"{name}.csv").write_text(original, encoding="utf-8")

    def test_rows_must_belong_to_the_request(self):
        original = CsvProvider.invoke
        for field, other in (("equipment_id", "K-301"), ("month", "2031-05")):
            def mislabelled(provider, tool, args, key=None):
                result = original(provider, tool, args, key)
                rows = tuple({**row, field: other} if field in row else row for row in result.data)
                return ToolResult(result.status, result.source, result.as_of, result.total,
                                  result.returned, data=rows)

            with self.subTest(field=field), mock.patch.object(CsvProvider, "invoke", mislabelled):
                self.assertIn(f"row for another {field}", self.reasons())

    def test_ok_with_no_rows(self):
        def hollow(provider, tool, args, key=None):
            return ToolResult("ok", "maintenance", "2031-03-14")

        with mock.patch.object(CsvProvider, "invoke", hollow):
            self.assertIn("0 rows", self.reasons())

    def test_reused_key_with_other_arguments_is_not_the_same_order(self):
        provider = WorkOrderProvider(self.state / "work_orders.json")
        args = {"equipment_id": "P-101", "month": "2031-04", "duration_days": 4}
        provider.invoke("create_work_order", args, "apr-1")
        with self.assertRaisesRegex(ValueError, "another order"):
            provider.invoke("create_work_order", {**args, "duration_days": 9}, "apr-1")
        self.assertEqual(len(self.work_orders()), 1)

    def test_old_inspection_in_a_fresh_extract(self):
        self.edit_text("maintenance.csv", HISTORY, "P-101,2031-01-02,5.8,caution,4")
        self.edit_text("maintenance.csv", "P101,2031-02-10", "P101,2029-02-10")
        self.assertIn("maintenance history: latest inspection 2031-01-02 is 72 days old",
                      self.reasons())

    def test_old_standby_inspection(self):
        self.edit_text("maintenance.csv", STANDBY, "P-102,2029-03-12,2.1,normal,3")
        self.assertIn("standby P-102 maintenance history: latest inspection 2029-03-12",
                      self.reasons())

    def test_inspection_on_the_last_allowed_day_and_old_history(self):
        self.edit_text("maintenance.csv", STANDBY, "P-102,2031-02-13,2.1,normal,3")
        self.edit_text("maintenance.csv", "P101,2031-02-10", "P101,2029-02-10")
        self.assertEqual(self.answer().verdict, Verdict.CONDITIONAL)

    def test_latest_inspection_is_chosen_by_date_not_text(self):
        self.edit_text("maintenance.csv", HISTORY, f"{HISTORY}\nP-101,20310220,1.0,normal,1")
        self.assertIn("vibration 5.8", self.answer().reasons[0].text)

    def test_enabled_must_be_true(self):
        self.edit_json("directory.json", lambda d: d["users"]["planner"].update(enabled="false"))
        with self.assertRaisesRegex(AuthenticationError, "disabled"):
            self.answer()


class EvidenceAccessTest(HarnessCase):
    def setUp(self):
        super().setUp()
        self.request = self.harness.request_work_order(self.token(), QUESTION)[1]

    def assert_hidden(self, user):
        with self.assertRaises(NotPermitted):
            self.harness.review(self.token(user), self.request.id)
        self.assertIn("approval.refused", self.events())

    def drop_plan_grant(self):
        self.edit_json("policy.json", lambda d: d["roles"]["maintenance_manager"][
            "may_call"].remove("get_production_plan"))

    def test_requester_who_lost_the_role(self):
        self.edit_json("directory.json", lambda d: d["users"]["planner"].update(roles=[]))
        self.assert_hidden("planner")

    def test_requester_who_lost_the_unit(self):
        self.edit_json("directory.json", lambda d: d["users"]["planner"].update(units=["U13"]))
        self.assert_hidden("planner")

    def test_approver_without_a_read_grant(self):
        self.drop_plan_grant()
        self.assert_hidden("manager")
        with self.assertRaisesRegex(NotPermitted, "get_production_plan"):
            self.harness.approve(self.token("manager"), self.request.id)
        self.assertEqual(self.work_orders(), [])
        self.assertEqual(self.harness.review(self.token(), self.request.id).status, "pending")

    def test_reject_returns_no_evidence(self):
        self.drop_plan_grant()
        closed = self.harness.reject(self.token("manager"), self.request.id, "no")
        self.assertEqual((closed.findings, closed.evidence_summary, closed.conditions),
                         ((), (), ()))

    def rewrite_request(self, change):
        path = self.state / "approvals.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        change(records[self.request.id])
        path.write_text(json.dumps(records), encoding="utf-8")

    def assert_not_executed(self, change, text):
        self.rewrite_request(change)
        with self.assertRaisesRegex(RequestStateError, text):
            self.harness.approve(self.token("manager"), self.request.id)
        self.assertEqual(self.work_orders(), [])

    def test_edited_arguments_with_a_matching_hash(self):
        def longer(record):
            record["args"]["duration_days"] = 40
            record["args_hash"] = digest(record["args"])

        self.assert_not_executed(longer, "do not match the evidence")

    def test_edited_evidence_list_or_tool(self):
        self.assert_not_executed(lambda r: r.update(evidence_calls=r["evidence_calls"][:1]),
                                 "do not match the evidence")
        self.assert_not_executed(lambda r: r.update(tool="get_maintenance"), "not a work order")


if __name__ == "__main__":
    unittest.main()
