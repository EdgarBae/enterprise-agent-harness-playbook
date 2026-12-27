"""The only path from a proposed call to a provider."""
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from itertools import islice
from typing import Any

from .models import (ApprovalRequest, AuditUnavailable, Principal, ToolCall, ToolResult,
                     ToolSpec, digest)
from .ports import AuditLog, PolicyEngine, ToolProvider


AUDIT_INCOMPLETE = "audit record is incomplete"


MAX_TEXT, MAX_KEYS, MAX_INT = 200, 20, 10 ** 18


def argument_error(spec: ToolSpec, args: Mapping[str, Any]) -> str | None:
    """Why the arguments do not match the tool specification, or None."""
    names = {p.name for p in spec.params}
    if missing := names - set(args):
        return f"missing argument: {', '.join(sorted(missing))}"
    if extra := set(args) - names:
        return f"unknown argument: {', '.join(sorted(map(str, extra)))}"
    for param in spec.params:
        value = args[param.name]
        if type(value) is not param.type:
            return f"{param.name} must be {param.type.__name__}"
        if param.pattern and not re.fullmatch(param.pattern, value):
            return f"{param.name} has an invalid format"
        if param.bounds and not param.bounds[0] <= value <= param.bounds[1]:
            return f"{param.name} is out of range"
    return None


def _plain(value: object) -> object:
    """A small immutable scalar as it is; anything else only as a note of what it was."""
    if value is None or type(value) in (bool, float):
        return value
    if type(value) is int and -MAX_INT < value < MAX_INT:
        return value
    if type(value) is str and len(value) <= MAX_TEXT:
        return value
    return f"<unusable {type(value).__name__}>"


def plain_call(call: object) -> ToolCall:
    """A private plain copy of a proposed call. Raises if it is not a usable ToolCall."""
    if not (isinstance(call, ToolCall) and isinstance(call.tool, str)
            and isinstance(call.args, Mapping)):
        raise TypeError("not a tool call")
    items = islice(dict(call.args).items(), MAX_KEYS)  # far more than any tool takes
    return ToolCall(str.__str__(call.tool)[:MAX_TEXT],
                    {_plain(key): _plain(value) for key, value in items})


class ToolGateway:
    """Validates, authorizes, audits and executes tool calls."""

    def __init__(self, providers: Sequence[ToolProvider], policy: PolicyEngine,
                 audit: AuditLog) -> None:
        self._providers = {spec.name: (spec, p) for p in providers for spec in p.specs()}
        self._policy = policy
        self._audit = audit

    def spec(self, tool: str) -> ToolSpec:
        """Specification of a registered tool."""
        return self._providers[tool][0]

    def call(self, principal: Principal, call: ToolCall, visible: Collection[str],
             trace_id: str, actor: str = "") -> ToolResult:
        """Run a read tool. A write tool is never executed here.

        principal is whose permissions apply; actor, if given, is who is running it for them.
        """
        who = (actor or principal.user_id, principal.user_id if actor else "")
        try:  # arguments are read once, so what is checked is what is executed
            call = plain_call(call)
        except Exception:
            return self._refuse(who, ToolCall("invalid", {}), trace_id, "error",
                                "not a valid tool call")
        if call.tool not in self._providers:
            return self._refuse(who, call, trace_id, "denied", "unknown tool")
        if call.tool not in visible:
            return self._refuse(who, call, trace_id, "denied",
                                "tool is not visible for this question")
        spec = self.spec(call.tool)
        if error := argument_error(spec, call.args):
            return self._refuse(who, call, trace_id, "error", error)
        decision = self._policy.authorize(principal, spec, call.args)
        if not decision.allowed:
            return self._refuse(who, call, trace_id, "denied", decision.reason)
        if spec.writes:
            return self._refuse(who, call, trace_id, "approval_required",
                                "a second person must approve this write")
        return self._execute(who, call, trace_id)

    def execute_approved(self, approver: Principal, request: ApprovalRequest,
                         trace_id: str) -> ToolResult:
        """Execute exactly the arguments of an approved request, keyed by the request id."""
        call = ToolCall(request.tool, dict(request.args))
        who = (approver.user_id, "")
        spec = self.spec(request.tool)
        if request.status != "approved" or digest(call.args) != request.args_hash:
            return self._refuse(who, call, trace_id, "denied", "request is not approved")
        decision = self._policy.authorize_approval(approver, spec, call.args)
        if not decision.allowed:
            return self._refuse(who, call, trace_id, "denied", decision.reason)
        return self._execute(who, call, trace_id, request.id)

    def _execute(self, who: tuple[str, str], call: ToolCall, trace_id: str,
                 idempotency_key: str | None = None) -> ToolResult:
        spec, provider = self._providers[call.tool]
        try:
            self._record(who, call, trace_id, "tool.attempt")
        except AuditUnavailable:
            return ToolResult("error", spec.source,
                              message="audit log unavailable, call not executed")
        try:
            result = provider.invoke(call.tool, dict(call.args), idempotency_key)
        except Exception as error:  # nothing internal may leak to the planner or the user
            result = ToolResult("error", spec.source,
                                message=f"provider failed: {type(error).__name__}")
        try:
            self._record(who, call, trace_id, "tool.result", result.status, result.message)
        except AuditUnavailable:
            if not spec.writes:
                return ToolResult("error", spec.source, message="audit log unavailable")
            # The write has already happened, so it must be reported as it is.
            result = replace(result, message=f"{result.message}; {AUDIT_INCOMPLETE}")
        return result

    def _refuse(self, who: tuple[str, str], call: ToolCall, trace_id: str, status: str,
                reason: str) -> ToolResult:
        try:
            self._record(who, call, trace_id, f"tool.{status}", status, reason)
        except AuditUnavailable:
            pass  # refusing is safe even when it cannot be recorded
        known = call.tool in self._providers
        source = self.spec(call.tool).source if known else call.tool
        return ToolResult(status, source, message=reason)

    def _record(self, who: tuple[str, str], call: ToolCall, trace_id: str, event: str,
                outcome: str = "", detail: str = "") -> None:
        self._audit.record(trace_id=trace_id, actor=who[0], on_behalf_of=who[1], event=event,
                           tool=call.tool, args=call.args, outcome=outcome, detail=detail)
