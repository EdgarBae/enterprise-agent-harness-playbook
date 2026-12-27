"""Writes: two people, re-checked evidence, exactly once."""
import json
import unittest
from unittest import mock

from harness.models import AuditUnavailable, NotPermitted, RequestStateError, digest
from harness.providers import WorkOrderProvider
from support import QUESTION, HarnessCase


class ApprovalTest(HarnessCase):
    def request(self):
        _, request = self.harness.request_work_order(self.token(), QUESTION)
        return request

    def approve(self, request_id, user="manager"):
        return self.harness.approve(self.token(user), request_id)

    def stored(self, request_id):
        path = self.state / "approvals.json"
        return json.loads(path.read_text(encoding="utf-8"))[request_id]

    def assert_refused(self, request_id, error, text, user="manager"):
        with self.assertRaisesRegex(error, text):
            self.approve(request_id, user)
        self.assertEqual(self.work_orders(), [])

    def test_happy_path(self):
        request = self.request()
        self.assertEqual((request.status, self.work_orders()), ("pending", []))
        done, result = self.approve(request.id)
        self.assertEqual((done.status, result.status), ("executed", "ok"))
        [order] = self.work_orders()
        self.assertEqual(order, {"order_id": "WO-0001", "idempotency_key": request.id,
                                 **request.args})
        self.assertIn("approval.executed", self.events())

    def test_only_actionable_verdicts_create_a_request(self):
        for equipment in ("E-201", "P-102"):
            question = QUESTION.replace("P-101", equipment)
            self.assertIsNone(self.harness.request_work_order(self.token(), question)[1])

    def test_requester_needs_the_write_permission(self):
        with self.assertRaises(NotPermitted):
            self.harness.request_work_order(self.token("manager"), QUESTION)

    def test_self_approval_is_refused_even_with_both_roles(self):
        request = self.request()
        self.assert_refused(request.id, NotPermitted, "own request", "planner")
        self.edit_json("directory.json", lambda d: d["users"]["planner"]["roles"].append(
            "maintenance_manager"))
        self.assert_refused(request.id, NotPermitted, "own request", "planner")

    def test_approver_needs_the_role_and_the_unit(self):
        request = self.request()
        self.assert_refused(request.id, NotPermitted, "may approve", "maintainer")
        self.edit_json("directory.json", lambda d: d["users"]["manager"].update(units=["U13"]))
        self.assert_refused(request.id, NotPermitted, "outside your scope")

    def test_expired(self):
        request = self.request()
        self.clock.advance(minutes=30)
        self.assert_refused(request.id, RequestStateError, "expired")

    def test_tampered_arguments(self):
        request = self.request()
        path = self.state / "approvals.json"
        path.write_text(path.read_text(encoding="utf-8").replace(
            '"duration_days": 4', '"duration_days": 40'), encoding="utf-8")
        self.assertNotEqual(digest(self.stored(request.id)["args"]), request.args_hash)
        self.assert_refused(request.id, RequestStateError, "arguments were changed")

    def test_changed_evidence_makes_the_request_stale(self):
        request = self.request()
        self.edit_text("maintenance.csv", "2.1,normal", "2.2,normal")
        self.assert_refused(request.id, RequestStateError, "evidence has changed")
        self.assertEqual(self.stored(request.id)["status"], "stale")

    def move_business_date(self, today, source_date):
        def change(meta):
            meta["virtual_today"] = today
            for source in meta["sources"].values():
                source["as_of"] = source_date or source["as_of"]

        self.edit_json("sources.json", change)
        self.harness = self.build()

    def test_later_business_date_with_stale_evidence(self):
        request = self.request()
        self.move_business_date("2031-03-29", None)
        self.assert_refused(request.id, RequestStateError, "evidence has changed")

    def test_later_business_month_with_fresh_evidence(self):
        request = self.request()
        self.move_business_date("2031-04-01", "2031-03-31")
        self.assert_refused(request.id, RequestStateError, "evidence has changed")

    def test_review_shows_what_would_be_executed(self):
        request = self.request()
        path = self.state / "approvals.json"
        path.write_text(path.read_text(encoding="utf-8").replace(
            request.preview, "Nothing to worry about"), encoding="utf-8")
        for user in ("manager", "planner"):
            shown = self.harness.review(self.token(user), request.id)
            self.assertEqual(shown.preview, request.preview)
        self.assertEqual(len(shown.evidence_summary), 4)
        self.assertIn('production plan {"process_id": "U11", "month": "2031-04"}: ok, '
                      "as of 2031-03-01", shown.evidence_summary)
        self.assertTrue(any("stoppable 2 days" in text for text in shown.findings))
        self.assertEqual(self.events().count("approval.reviewed"), 2)
        self.assertEqual(self.stored(request.id)["status"], "pending")

    def test_review_is_refused_to_others(self):
        request = self.request()
        for user in ("maintainer", "planner_u13", "auditor"):
            with self.assertRaises(NotPermitted):
                self.harness.review(self.token(user), request.id)
        self.edit_json("directory.json", lambda d: d["users"]["manager"].update(units=["U13"]))
        with self.assertRaisesRegex(NotPermitted, "outside your scope"):
            self.harness.review(self.token("manager"), request.id)
        self.assertEqual(self.events().count("approval.refused"), 4)

    def test_audit_failing_after_the_write_still_reports_execution(self):
        request = self.request()
        original = WorkOrderProvider.invoke

        def write_then_lose_the_log(provider, *args):
            result = original(provider, *args)
            self.break_audit_log()
            return result

        with mock.patch.object(WorkOrderProvider, "invoke", write_then_lose_the_log):
            done, result = self.approve(request.id)
        self.assertEqual((done.status, result.status), ("executed", "ok"))
        self.assertEqual(result.message, "order created; audit record is incomplete")
        self.assertEqual(self.stored(request.id)["status"], "executed")
        self.assertEqual(len(self.work_orders()), 1)

    def test_requester_disabled_or_stripped_before_approval(self):
        for change, text in (({"enabled": False}, "disabled user"),
                             ({"enabled": True, "roles": []}, "no longer authorised")):
            self.edit_json("directory.json", lambda d: d["users"]["planner"].update(
                enabled=True, roles=["maintenance_planner"]))
            request = self.request()
            self.edit_json("directory.json", lambda d: d["users"]["planner"].update(change))
            self.assert_refused(request.id, RequestStateError, text)

    def test_second_approval_executes_nothing(self):
        request = self.request()
        self.approve(request.id)
        with self.assertRaisesRegex(RequestStateError, "executed, not pending"):
            self.approve(request.id)
        self.assertEqual(len(self.work_orders()), 1)

    def test_reject(self):
        request = self.request()
        closed = self.harness.reject(self.token("manager"), request.id, "wrong month")
        self.assertEqual((closed.status, closed.note), ("rejected", "wrong month"))
        self.assert_refused(request.id, RequestStateError, "rejected, not pending")

    def test_unknown_request(self):
        self.assert_refused("apr-none", RequestStateError, "unknown request")

    def test_audit_unavailable_means_no_execution(self):
        request = self.request()
        self.break_audit_log()
        self.assert_refused(request.id, AuditUnavailable, "unavailable")
        self.assertEqual(self.stored(request.id)["status"], "pending")

    def test_failed_execution_is_marked_failed(self):
        request = self.request()
        (self.state / "work_orders.json").mkdir()
        done, result = self.approve(request.id)
        self.assertEqual((done.status, result.status), ("failed", "error"))


if __name__ == "__main__":
    unittest.main()
