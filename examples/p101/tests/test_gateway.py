"""Authorization, argument validation and failure handling at the gateway."""
import unittest
from unittest import mock

from harness.approvals import FileApprovalStore
from harness.audit import JsonlAuditLog
from harness.gateway import ToolGateway
from harness.knowledge import JsonKnowledgeStore
from harness.models import ToolCall, Verdict
from harness.policy import RolePolicy
from harness.providers import MaintenanceProvider, WorkOrderProvider
from harness.wiring import ROOT
from support import QUESTION, HarnessCase

READS = ["get_maintenance", "get_spare_parts"]


class GatewayTest(HarnessCase):
    def setUp(self):
        super().setUp()
        knowledge = JsonKnowledgeStore(ROOT / "knowledge" / "ontology.json",
                                       self.data / "equipment_names.csv")
        self.provider = MaintenanceProvider(self.data, knowledge.aliases())
        self.gateway = ToolGateway(
            [self.provider, WorkOrderProvider(self.state / "work_orders.json")],
            RolePolicy(self.data / "policy.json", knowledge),
            JsonlAuditLog(self.state / "audit.jsonl", self.clock))

    def call(self, user, tool, visible=None, **args):
        principal = self.identity.lookup(user)
        return self.gateway.call(principal, ToolCall(tool, args), visible or READS, "trace")

    def test_allowed_and_empty_are_different(self):
        self.assertEqual(self.call("planner", "get_maintenance", equipment_id="P-101").status, "ok")
        self.assertEqual(self.call("planner", "get_spare_parts", equipment_id="P-102").status,
                         "empty")

    def test_default_deny(self):
        for user in ("guest", "auditor"):
            self.assertEqual(self.call(user, "get_maintenance", equipment_id="P-101").status,
                             "denied")
        self.edit_json("directory.json", lambda d: d["users"]["guest"].update(
            roles=["not_in_policy"], units=["U11"]))
        self.assertEqual(self.call("guest", "get_maintenance", equipment_id="P-101").status,
                         "denied")

    def test_unit_scope_and_unresolvable_resource(self):
        outside = self.call("planner_u13", "get_maintenance", equipment_id="P-101")
        self.assertEqual((outside.status, outside.data), ("denied", ()))
        unknown = self.call("planner", "get_maintenance", equipment_id="Z-999")
        self.assertEqual(unknown.status, "denied")
        self.assertIn("cannot resolve", unknown.message)

    def test_argument_validation(self):
        bad = [{}, {"equipment_id": "P-101", "extra": "1"}, {"equipment_id": 101},
               {"equipment_id": "P-101' OR 1=1"}]
        for args in bad:
            with self.subTest(args=args):
                self.assertEqual(self.call("planner", "get_maintenance", **args).status, "error")
        self.assertNotIn("tool.attempt", self.events())

    def test_unknown_and_invisible_tools_are_denied(self):
        self.assertEqual(self.call("planner", "drop_tables").status, "denied")
        hidden = self.call("planner", "get_spare_parts", ["get_maintenance"],
                           equipment_id="P-101")
        self.assertEqual(hidden.status, "denied")
        self.assertEqual(self.events(), ["tool.denied", "tool.denied"])

    def test_write_tool_only_reports_that_approval_is_needed(self):
        result = self.call("planner", "create_work_order", ["create_work_order"],
                           equipment_id="P-101", month="2031-04", duration_days=4)
        self.assertEqual(result.status, "approval_required")
        self.assertEqual(self.work_orders(), [])

    def test_provider_exception_hides_internals(self):
        with mock.patch.object(self.provider, "invoke", side_effect=OSError("secret path")):
            result = self.call("planner", "get_maintenance", equipment_id="P-101")
        self.assertEqual((result.status, result.message), ("error", "provider failed: OSError"))

    def test_audit_unavailable_means_no_execution(self):
        self.break_audit_log()
        with mock.patch.object(self.provider, "invoke") as invoke:
            result = self.call("planner", "get_maintenance", equipment_id="P-101")
        self.assertEqual(result.status, "error")
        invoke.assert_not_called()

    def test_truncated_result_cannot_be_decided(self):
        original = MaintenanceProvider.invoke

        def one_row_pages(provider, *args):
            provider._page_size = 1
            return original(provider, *args)

        with mock.patch.object(MaintenanceProvider, "invoke", one_row_pages):
            answer = self.harness.ask(self.token(), QUESTION)
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE)
        self.assertIn("truncated (1 of 2 rows)", answer.reasons[0].text)

    def test_unreadable_field_cannot_be_decided(self):
        self.edit_text("spare_parts.csv", "bearing,4", "bearing,many")
        answer = self.harness.ask(self.token(), QUESTION)
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE)
        self.assertIn("unreadable", answer.reasons[0].text)

    def test_missing_approval_store_is_empty(self):
        self.assertIsNone(FileApprovalStore(self.state / "none.json").get("apr-0"))


if __name__ == "__main__":
    unittest.main()
