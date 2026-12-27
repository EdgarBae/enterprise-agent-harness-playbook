"""Immutable values that cross the boundaries between harness components, and errors."""
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any


class AuthenticationError(Exception):
    """The token does not prove who is calling."""


class NotPermitted(Exception):
    """The caller is known but may not do this."""


class RequestStateError(Exception):
    """An approval request is unknown or not in a state that allows the action."""


class AuditUnavailable(Exception):
    """The audit log cannot be written, so nothing consequential may happen."""


class Verdict(str, Enum):
    """Outcome of a decision. Only the verification rules produce it."""

    FEASIBLE = "FEASIBLE"
    CONDITIONAL = "CONDITIONAL"
    NOT_FEASIBLE = "NOT_FEASIBLE"
    CANNOT_DECIDE = "CANNOT_DECIDE"


@dataclass(frozen=True)
class Principal:
    """An authenticated user with the roles and process units they hold right now."""

    user_id: str
    roles: tuple[str, ...]
    units: tuple[str, ...]


@dataclass(frozen=True)
class ParamSpec:
    """One required tool argument."""

    name: str
    type: type
    pattern: str | None = None
    bounds: tuple[int, int] | None = None


@dataclass(frozen=True)
class ToolSpec:
    """What a tool accepts, the argument naming its resource, its data source, writes or not."""

    name: str
    description: str
    params: tuple[ParamSpec, ...]
    resource_arg: str
    source: str
    writes: bool = False


@dataclass(frozen=True)
class ToolCall:
    """A proposed call. Proposing it does not execute it."""

    tool: str
    args: Mapping[str, Any]


@dataclass(frozen=True)
class ToolResult:
    """The common shape of every tool result.

    status is one of: ok, empty, denied, error, approval_required.
    """

    status: str
    source: str
    as_of: str | None = None
    total: int = 0
    returned: int = 0
    truncated: bool = False
    next_cursor: str | None = None
    data: tuple[Mapping[str, Any], ...] = ()
    message: str = ""


@dataclass(frozen=True)
class AccessDecision:
    """Answer of the policy engine."""

    allowed: bool
    reason: str = ""


@dataclass(frozen=True)
class QuestionContext:
    """What the harness resolved from the question before any planning."""

    equipment_id: str
    process_id: str
    month: str
    standby_id: str | None
    rules: Mapping[str, Any]
    business_date: date


@dataclass(frozen=True)
class Finding:
    """One checked fact, its effect on the verdict and what to do about it."""

    level: Verdict
    text: str
    next_action: str | None = None
    basis: str | None = None


@dataclass(frozen=True)
class Answer:
    """The reply to one question, with the evidence and steps behind it."""

    trace_id: str
    question: str
    user: str
    business_date: str
    target_month: str
    verdict: Verdict
    reasons: tuple[Finding, ...]
    next_actions: tuple[str, ...]
    evidence: tuple[Mapping[str, Any], ...] = ()
    steps: tuple[str, ...] = ()


@dataclass(frozen=True)
class ApprovalRequest:
    """A write that waits for a second person.

    status is one of: pending, approved, executed, failed, rejected, stale.
    """

    id: str
    requester: str
    tool: str
    args: Mapping[str, Any]
    args_hash: str
    preview: str
    question: str
    business_date: str
    verdict: Verdict
    conditions: tuple[str, ...]
    findings: tuple[str, ...]
    evidence_summary: tuple[str, ...]
    evidence_calls: tuple[Mapping[str, Any], ...]
    evidence_fingerprint: str
    created_at: str
    expires_at: str
    status: str = "pending"
    note: str = field(default="")


@dataclass(frozen=True)
class RunLimits:
    """Bounds that stop a planner which never finishes."""

    max_steps: int = 4
    max_tool_calls: int = 8


def canonical(value: Any) -> str:
    """The one JSON form used for hashing and for writing the audit log."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    """SHA-256 of the canonical JSON form of a value."""
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()
