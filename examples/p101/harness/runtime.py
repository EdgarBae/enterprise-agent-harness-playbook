"""The harness: authentication, the planning loop, verification and approvals."""
import json
import secrets
from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import replace
from datetime import date, datetime, timedelta
from itertools import islice

from .gateway import AUDIT_INCOMPLETE, ToolGateway, plain_call
from .models import (Answer, ApprovalRequest, AuditUnavailable, AuthenticationError, Finding,
                     NotPermitted, Principal, QuestionContext, RequestStateError, RunLimits,
                     ToolCall, ToolResult, Verdict, digest)
from .ports import ApprovalStore, AuditLog, IdentityProvider, KnowledgeStore, Planner, PolicyEngine
from .router import route
from .verification import LABELS, Assessment, Verifier, next_month

APPROVAL_TTL = timedelta(minutes=30)
WRITE_TOOL = "create_work_order"
ACTIONABLE = (Verdict.FEASIBLE, Verdict.CONDITIONAL)


def fingerprint(assessment: Assessment) -> str:
    """Hash of the verdict and of the evidence it rests on."""
    return digest({
        "verdict": assessment.verdict.value,
        "findings": [f.text for f in assessment.findings],
        "evidence": [[c.tool, dict(c.args), r.status, r.as_of, [dict(row) for row in r.data]]
                     for c, r in assessment.used],
    })


def preview(args: Mapping) -> str:
    """One sentence describing a work order, derived only from its arguments."""
    return (f"Create a work order for {args['equipment_id']} in {args['month']}, "
            f"{args['duration_days']} days")


def evidence_calls(assessment: Assessment) -> tuple[dict, ...]:
    """The reads a decision rests on, in a form that can be stored and authorised again."""
    return tuple({"tool": c.tool, "args": dict(c.args)} for c, _ in assessment.used)


class Harness:
    """Every public method takes a token. A user name is never accepted as proof."""

    def __init__(self, *, identity: IdentityProvider, policy: PolicyEngine,
                 knowledge: KnowledgeStore, planner: Planner, gateway: ToolGateway,
                 verifier: Verifier, approvals: ApprovalStore, audit: AuditLog,
                 business_date: date, clock: Callable[[], datetime],
                 limits: RunLimits) -> None:
        self._identity = identity
        self._policy = policy
        self._knowledge = knowledge
        self._planner = planner
        self._gateway = gateway
        self._verifier = verifier
        self._approvals = approvals
        self._audit = audit
        self._business_date = business_date
        self._clock = clock
        self._limits = limits

    def ask(self, token: str, question: str, as_of: date | None = None) -> Answer:
        """Answer a question as the authenticated user. Never writes business data."""
        answer, _ = self._evaluate(self._authenticate(token), question,
                                   as_of or self._business_date)
        return answer

    def request_work_order(self, token: str, question: str
                           ) -> tuple[Answer, ApprovalRequest | None]:
        """Ask, and if the job is possible, queue a work order for a second person.

        There is no as_of here: a chosen past date would get around the staleness check.
        """
        principal = self._authenticate(token)
        today = self._business_date
        answer, assessment = self._evaluate(principal, question, today)
        if answer.verdict not in ACTIONABLE or assessment is None:
            return answer, None
        args = dict(assessment.work_order or {})
        gate = self._gateway.call(principal, ToolCall(WRITE_TOOL, args), [WRITE_TOOL],
                                  answer.trace_id)
        if gate.status != "approval_required":
            raise NotPermitted(f"cannot request a work order: {gate.message}")
        now = self._clock()
        conditions = tuple(f.next_action for f in assessment.findings
                           if f.level is Verdict.CONDITIONAL and f.next_action)
        request = ApprovalRequest(
            id=f"apr-{secrets.token_hex(4)}", requester=principal.user_id, tool=WRITE_TOOL,
            args=args, args_hash=digest(args), preview=preview(args),
            findings=tuple(f.text for f in assessment.findings),
            evidence_summary=tuple(
                f"{LABELS[c.tool]} {json.dumps(dict(c.args))}: {res.status}, as of {res.as_of}"
                for c, res in assessment.used),
            evidence_calls=evidence_calls(assessment),
            question=question, business_date=today.isoformat(), verdict=answer.verdict,
            conditions=conditions, evidence_fingerprint=fingerprint(assessment),
            created_at=now.isoformat(), expires_at=(now + APPROVAL_TTL).isoformat())
        self._note(principal, request, "approval.requested", answer.trace_id)
        self._approvals.save(request)
        return answer, request

    def review(self, token: str, request_id: str) -> ApprovalRequest:
        """Show a request to its requester or to someone who may approve it. Changes nothing."""
        principal = self._authenticate(token)
        trace_id = secrets.token_hex(6)
        request = self._find_request(principal, request_id, trace_id)
        if principal.user_id == request.requester:
            decision = self._policy.authorize(
                principal, self._gateway.spec(WRITE_TOOL), request.args)
            if not decision.allowed:
                self._refuse(principal, request, trace_id, NotPermitted(decision.reason))
        else:
            self._check_approver(principal, request, trace_id)
        self._check_args(principal, request, trace_id)
        self._check_evidence(principal, request, trace_id)
        self._note(principal, request, "approval.reviewed", trace_id)
        return replace(request, preview=preview(request.args))

    def approve(self, token: str, request_id: str) -> tuple[ApprovalRequest, ToolResult]:
        """Re-check everything, then execute the approved arguments once."""
        approver = self._authenticate(token)
        trace_id = secrets.token_hex(6)
        request = self._find_request(approver, request_id, trace_id)
        if approver.user_id == request.requester:
            self._refuse(approver, request, trace_id,
                         NotPermitted("requesters cannot approve their own request"))
        self._check_open(approver, request, trace_id)
        # Written before anything changes: without an audit log the request stays pending.
        self._note(approver, request, "approval.attempt", trace_id)
        self._check_args(approver, request, trace_id)
        self._check_evidence(approver, request, trace_id)
        try:
            requester = self._identity.lookup(request.requester)
        except AuthenticationError as error:
            self._make_stale(approver, request, trace_id, f"requester is now an {error}")
        decision = self._policy.authorize(requester, self._gateway.spec(WRITE_TOOL),
                                          request.args)
        if not decision.allowed:
            self._make_stale(approver, request, trace_id,
                             f"requester is no longer authorised: {decision.reason}")
        _, current = self._evaluate(requester, request.question, self._business_date, trace_id,
                                    approver.user_id)
        if current is None or fingerprint(current) != request.evidence_fingerprint:
            self._make_stale(approver, request, trace_id, "the evidence has changed")
        if (dict(request.args) != current.work_order
                or request.evidence_calls != evidence_calls(current)):
            self._refuse(approver, request, trace_id,
                         RequestStateError("stored arguments or evidence list "
                                           "do not match the evidence"))

        self._note(approver, request, "approval.granted", trace_id)
        request = replace(request, status="approved", note=f"approved by {approver.user_id}")
        self._approvals.save(request)
        result = self._gateway.execute_approved(approver, request, trace_id)
        request = replace(request, status="executed" if result.status == "ok" else "failed")
        self._approvals.save(request)
        try:
            self._note(approver, request, f"approval.{request.status}", trace_id, result.message)
        except AuditUnavailable:  # the outcome stands and must reach the caller
            if not result.message.endswith(AUDIT_INCOMPLETE):
                result = replace(result, message=f"{result.message}; {AUDIT_INCOMPLETE}")
        return request, result

    def reject(self, token: str, request_id: str, reason: str) -> ApprovalRequest:
        """Close a pending request without executing it."""
        approver = self._authenticate(token)
        trace_id = secrets.token_hex(6)
        request = self._find_request(approver, request_id, trace_id)
        self._check_open(approver, request, trace_id)
        self._note(approver, request, "approval.rejected", trace_id, reason)
        request = replace(request, status="rejected", note=reason)
        self._approvals.save(request)
        # Rejecting needs no evidence, so none is handed back.
        return replace(request, findings=(), evidence_summary=(), conditions=())

    def read_audit(self, token: str) -> tuple[list[dict], tuple[bool, int | None]]:
        """Records and chain status, for auditors only."""
        principal = self._authenticate(token)
        decision = self._policy.authorize_audit_read(principal)
        if not decision.allowed:
            self._audit.record(trace_id="-", actor=principal.user_id, event="audit.denied",
                               detail=decision.reason)
            raise NotPermitted(decision.reason)
        failed = None
        try:
            self._audit.record(trace_id="-", actor=principal.user_id, event="audit.read")
        except AuditUnavailable as error:
            failed = error
        chain = self._audit.verify()
        if failed and chain[0]:  # a damaged log must still be readable to be investigated
            raise failed
        return self._audit.entries(), chain

    def _authenticate(self, token: str) -> Principal:
        try:
            return self._identity.verify(token)
        except AuthenticationError as error:
            try:
                self._audit.record(trace_id="-", actor="unknown", event="auth.rejected",
                                   detail=str(error))
            except AuditUnavailable:
                pass  # the caller is rejected either way
            raise

    def _find_request(self, person: Principal, request_id: str,
                      trace_id: str) -> ApprovalRequest:
        request = self._approvals.get(request_id)
        if request is None:
            self._audit.record(trace_id=trace_id, actor=person.user_id, event="approval.refused",
                               outcome=request_id, detail="unknown request")
            raise RequestStateError(f"unknown request {request_id}")
        return request

    def _check_open(self, approver: Principal, request: ApprovalRequest, trace_id: str) -> None:
        """The person may decide on this write, and it is still pending and unexpired."""
        self._check_approver(approver, request, trace_id)
        if request.status != "pending":
            self._refuse(approver, request, trace_id,
                         RequestStateError(f"request is {request.status}, not pending"))
        if self._clock() >= datetime.fromisoformat(request.expires_at):
            self._refuse(approver, request, trace_id, RequestStateError("request has expired"))

    def _check_approver(self, person: Principal, request: ApprovalRequest,
                        trace_id: str) -> None:
        decision = self._policy.authorize_approval(
            person, self._gateway.spec(WRITE_TOOL), request.args)
        if not decision.allowed:
            self._refuse(person, request, trace_id, NotPermitted(decision.reason))

    def _check_evidence(self, person: Principal, request: ApprovalRequest,
                        trace_id: str) -> None:
        """Nobody sees or approves evidence they could not read themselves today."""
        for item in request.evidence_calls:
            decision = self._policy.authorize(
                person, self._gateway.spec(item["tool"]), item["args"])
            if not decision.allowed:
                self._refuse(person, request, trace_id,
                             NotPermitted(f"evidence you may not see: {decision.reason}"))

    def _check_args(self, person: Principal, request: ApprovalRequest, trace_id: str) -> None:
        if request.tool != WRITE_TOOL:
            self._refuse(person, request, trace_id, RequestStateError("not a work order request"))
        if digest(dict(request.args)) != request.args_hash:
            self._refuse(person, request, trace_id,
                         RequestStateError("arguments were changed after the request"))

    def _refuse(self, actor: Principal, request: ApprovalRequest, trace_id: str,
                error: Exception) -> None:
        self._note(actor, request, "approval.refused", trace_id, str(error))
        raise error

    def _make_stale(self, actor: Principal, request: ApprovalRequest, trace_id: str,
                    reason: str) -> None:
        self._approvals.save(replace(request, status="stale", note=reason))
        self._refuse(actor, request, trace_id,
                     RequestStateError(f"request is stale: {reason}"))

    def _note(self, actor: Principal, request: ApprovalRequest, event: str, trace_id: str,
              detail: str = "") -> None:
        self._audit.record(trace_id=trace_id, actor=actor.user_id, event=event,
                           tool=request.tool, args=request.args, outcome=request.id,
                           detail=detail)

    def _try_record(self, principal: Principal, actor: str, trace_id: str, event: str,
                    detail: str) -> None:
        """Note something that read and changed nothing, so it may go unrecorded."""
        try:
            self._audit.record(trace_id=trace_id, actor=actor or principal.user_id,
                               on_behalf_of=principal.user_id if actor else "", event=event,
                               detail=detail)
        except AuditUnavailable:
            pass

    def _evaluate(self, principal: Principal, question: str, today: date,
                  trace_id: str | None = None, actor: str = ""
                  ) -> tuple[Answer, Assessment | None]:
        """Route, resolve names, run the planning loop, verify and decide."""
        trace_id = trace_id or secrets.token_hex(6)
        month = next_month(today).strftime("%Y-%m")
        steps: list[str] = []

        def answer(verdict: Verdict, reasons: tuple[Finding, ...], actions: list[str],
                   evidence: tuple = ()) -> Answer:
            steps.append(f"verdict: {verdict.value}")
            return Answer(trace_id, question, principal.user_id, today.isoformat(), month,
                          verdict, reasons, tuple(actions), evidence, tuple(steps))

        def cannot(reason: str, action: str) -> tuple[Answer, None]:
            self._try_record(principal, actor, trace_id, "question.unresolved", reason)
            finding = Finding(Verdict.CANNOT_DECIDE, reason, action)
            return answer(Verdict.CANNOT_DECIDE, (finding,), [action]), None

        matched = route(question)
        if matched is None:
            steps.append("routing: no matching domain")
            return cannot("out of scope question",
                          "Ask whether one equipment can be maintained next month.")
        steps.append(f"routing: {matched.domain}, visible tools {', '.join(matched.tools)}")
        found = self._knowledge.find_equipment(question)
        unknown = self._knowledge.unknown_tags(question)
        if unknown or len(found) != 1:
            steps.append(f"names: {len(found)} equipment found, {len(unknown)} unknown")
            reason = (f"unknown equipment {', '.join(unknown)}" if unknown
                      else "more than one equipment" if found else "unknown equipment")
            return cannot(reason, "Ask again with exactly one registered equipment name.")
        equipment_id, alias = next(iter(found.items()))
        process_id = self._knowledge.unit_of(equipment_id)
        if process_id is None:
            return cannot(f"{equipment_id} has no process unit",
                          "Register the unit of this equipment.")
        steps.append(f"names: {alias} = {equipment_id}")
        steps.append(f"knowledge: {equipment_id} is part of {process_id}, which makes "
                     f"{', '.join(self._knowledge.products_of(process_id))}")
        context = QuestionContext(equipment_id, process_id, month,
                                  self._knowledge.standby_for(equipment_id),
                                  self._knowledge.rules(), today)

        results, stopped = self._plan(principal, context, matched.tools, trace_id, steps, actor)
        evidence = tuple({"source": r.source, "tool": c.tool, "label": LABELS.get(c.tool, c.tool),
                          "args": dict(c.args), "status": r.status, "returned": r.returned,
                          "total": r.total, "as_of": r.as_of} for c, r in results)
        if stopped:
            finding = Finding(Verdict.CANNOT_DECIDE, stopped, "Check the planner and ask again.")
            return answer(Verdict.CANNOT_DECIDE, (finding,), [finding.next_action],
                          evidence), None
        assessment = self._verifier.assess(context, results)
        actions = [f.next_action for f in assessment.findings if f.next_action]
        return answer(assessment.verdict, assessment.findings,
                      actions or ["Register the maintenance schedule."], evidence), assessment

    def _plan(self, principal: Principal, context: QuestionContext, visible: tuple[str, ...],
              trace_id: str, steps: list[str], actor: str
              ) -> tuple[list[tuple[ToolCall, ToolResult]], str | None]:
        """Ask the planner for calls until it stops or a limit is reached."""
        specs = [self._gateway.spec(name) for name in visible]
        results: list[tuple[ToolCall, ToolResult]] = []
        for step in range(1, self._limits.max_steps + 1):
            try:  # the planner only ever sees copies, and only copies of its calls are kept
                proposed = self._planner.next_calls(
                    deepcopy(context), deepcopy(specs), deepcopy(tuple(results)))
                calls = [plain_call(c)
                         for c in islice(proposed, self._limits.max_tool_calls + 1)]
            except Exception as error:
                problem = f"planner failed: {type(error).__name__}"
                self._try_record(principal, actor, trace_id, "planner.failed", problem)
                return results, problem
            if not calls:
                return results, None
            if len(results) + len(calls) > self._limits.max_tool_calls:
                return results, f"run limit reached: more than {self._limits.max_tool_calls} tool calls"
            for call in calls:
                result = self._gateway.call(principal, call, visible, trace_id, actor)
                results.append((call, result))
                steps.append(f"plan step {step}: {call.tool}"
                             f"({', '.join(f'{k}={v}' for k, v in call.args.items())})"
                             f" -> {result.status}")
        return results, f"run limit reached: more than {self._limits.max_steps} planning steps"
