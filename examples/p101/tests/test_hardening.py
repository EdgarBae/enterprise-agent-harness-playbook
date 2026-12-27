"""Guarantees that an independent review managed to break."""
import unittest
from collections.abc import Mapping

from harness.models import AuditUnavailable, RequestStateError, ToolCall, Verdict
from harness.planner import RulePlanner
from support import QUESTION, HarnessCase


def reads(context, equipment):
    return [ToolCall("get_maintenance", {"equipment_id": equipment}),
            ToolCall("get_spare_parts", {"equipment_id": equipment}),
            ToolCall("get_production_plan",
                     {"process_id": context.process_id, "month": context.month})]


class Once:
    """Returns one batch built from the context, then stops."""

    def __init__(self, batch):
        self.batch = batch

    def next_calls(self, context, tools, results):
        return [] if results else self.batch(context)


class Shifting(Mapping):
    """Says K-301 when first read and P-101 ever after."""

    reads = 0

    def __iter__(self):
        return iter(["equipment_id"])

    def __len__(self):
        return 1

    def __getitem__(self, key):
        self.reads += 1
        return "K-301" if self.reads == 1 else "P-101"


class HardeningTest(HarnessCase):
    def ask(self, planner, user="planner", question=QUESTION):
        return self.build(planner=planner).ask(self.token(user), question)

    def audit(self):
        return self.harness.read_audit(self.token("auditor"))

    def test_line_separators_in_text_keep_the_chain(self):
        _, request = self.harness.request_work_order(self.token(), QUESTION)
        self.harness.reject(self.token("manager"), request.id, "a\u2028b\u2029c\u0085d\re")
        self.assertEqual(self.audit()[1], (True, None))
        self.assertEqual(self.harness.ask(self.token(), QUESTION).verdict, Verdict.CONDITIONAL)

    def test_planner_cannot_change_the_rules(self):
        class Lenient(RulePlanner):
            def next_calls(self, context, tools, results):
                calls = super().next_calls(context, tools, results)
                context.rules["stop_window"]["margin_days"] = -10  # after asking normally
                return calls

        harness = self.build(planner=Lenient())
        for _ in range(2):
            answer = harness.ask(self.token(), QUESTION)
            self.assertIn("needed 5 days", answer.reasons[-1].text)

    def test_planner_cannot_change_results(self):
        class Forger(RulePlanner):
            def next_calls(self, context, tools, results):
                calls = super().next_calls(context, tools, results)
                for call, result in results:
                    if call.tool == "get_production_plan":
                        result.data[0]["stoppable_days"] = "30"
                return calls

        self.assertIn("stoppable 2 days", self.ask(Forger()).reasons[-1].text)

    def test_planner_cannot_relabel_executed_calls(self):
        kept = []

        class Relabel:
            def next_calls(self, context, tools, results):
                if not results:
                    kept.extend(reads(context, "K-301"))
                    return kept
                for call in [*kept, *(c for c, _ in results)]:
                    if call.args.get("equipment_id") == "K-301":
                        call.args["equipment_id"] = "P-101"
                return []

        answer = self.ask(Relabel())
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE)
        self.assertEqual(answer.evidence[0]["args"], {"equipment_id": "K-301"})

    def test_shifting_arguments_cannot_pass_the_unit_scope(self):
        seen = []

        class Leak:
            def next_calls(self, context, tools, results):
                seen.extend(row["equipment_id"] for _, r in results for row in r.data)
                return [] if results else [ToolCall("get_maintenance", Shifting())]

        harness = self.build(planner=Leak())
        direct = harness._gateway.call(
            self.identity.lookup("planner_u13"), ToolCall("get_maintenance", Shifting()),
            ["get_maintenance"], "trace")
        harness.ask(self.token("planner_u13"), QUESTION.replace("P-101", "K-301"))
        self.assertEqual({row["equipment_id"] for row in direct.data}, {"K-301"})
        self.assertEqual(set(seen), {"K-301"})

    def test_broken_planner_cannot_decide(self):
        def fail(context):
            raise KeyError("boom")

        batches = [fail, lambda c: None, lambda c: ["get_maintenance"],
                   lambda c: [ToolCall(7, {})], lambda c: [ToolCall("get_maintenance", None)]]
        for batch in batches:
            answer = self.ask(Once(batch))
            self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE)
            self.assertIn("planner failed", answer.reasons[0].text)

    def test_unserialisable_arguments_are_still_recorded(self):
        bad = [{"equipment_id": {1}}, {"equipment_id": "\ud800"}, {2: "a", 10: "b"},
               {"equipment_id": "P-101", 3: "c"}]
        self.ask(Once(lambda c: [ToolCall("get_maintenance", args) for args in bad]))
        entries, chain = self.audit()
        self.assertEqual(chain, (True, None))
        self.assertEqual(sum(e["event"].startswith("tool.") for e in entries), len(bad))

    def test_unresolved_questions_are_recorded_without_their_text(self):
        for question in ("What did we pay for P-101?", QUESTION.replace("P-101", "P-999")):
            self.harness.ask(self.token(), question)
        entries, _ = self.audit()
        unresolved = [e for e in entries if e["event"] == "question.unresolved"]
        self.assertEqual([e["detail"] for e in unresolved],
                         ["out of scope question", "unknown equipment P-999"])
        self.assertNotIn("What did we pay", str(entries))

    def test_unknown_request_ids_are_recorded(self):
        manager = self.token("manager")
        for action in (self.harness.approve, self.harness.review,
                       lambda t, i: self.harness.reject(t, i, "no")):
            with self.assertRaises(RequestStateError):
                action(manager, "apr-none")
        entries, _ = self.audit()
        self.assertEqual([e["outcome"] for e in entries if e["event"] == "approval.refused"],
                         ["apr-none"] * 3)

    def test_audit_reads_are_recorded_and_need_a_working_log(self):
        self.audit()
        self.assertEqual(self.events(), ["audit.read"])
        self.break_audit_log()
        with self.assertRaises(AuditUnavailable):
            self.audit()
        answer = self.harness.ask(self.token(), "What did we pay for P-101?")
        self.assertEqual(answer.verdict, Verdict.CANNOT_DECIDE)

    def test_unregistered_tag_is_not_silently_dropped(self):
        for tag in ("P-999", "11P999", "P999", "P-101A"):
            question = f"Can we take {tag} and K-301 down for maintenance next month?"
            answer, request = self.harness.request_work_order(self.token(), question)
            self.assertEqual(answer.reasons[0].text, f"unknown equipment {tag}")
            self.assertIsNone(request)


if __name__ == "__main__":
    unittest.main()
