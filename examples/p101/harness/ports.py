"""Interfaces between the harness and everything that could be replaced.

These are the seams where an agent SDK, a workflow framework or an MCP client would be
attached. No such adapter is included in this example.
"""
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from .models import (AccessDecision, ApprovalRequest, Principal, QuestionContext, ToolCall,
                     ToolResult, ToolSpec)


class IdentityProvider(Protocol):
    """Turns a token into a principal."""

    def verify(self, token: str) -> Principal:
        """Return the principal behind a token or raise AuthenticationError."""

    def lookup(self, user_id: str) -> Principal:
        """Return the current principal for an enabled user or raise AuthenticationError."""


class PolicyEngine(Protocol):
    """Decides what a principal may do. Anything not granted is denied."""

    def authorize(self, principal: Principal, spec: ToolSpec,
                  args: Mapping[str, Any]) -> AccessDecision:
        """May the principal call this tool on this resource?"""

    def authorize_approval(self, principal: Principal, spec: ToolSpec,
                           args: Mapping[str, Any]) -> AccessDecision:
        """May the principal approve or reject this write?"""

    def authorize_audit_read(self, principal: Principal) -> AccessDecision:
        """May the principal read the audit log?"""


class KnowledgeStore(Protocol):
    """Names, relations and rules of the business domain."""

    def find_equipment(self, question: str) -> dict[str, str]:
        """Map each equipment id mentioned in the text to the alias used for it."""

    def unknown_tags(self, question: str) -> list[str]:
        """Words shaped like equipment tags that name no registered equipment."""

    def unit_of(self, resource_id: str) -> str | None:
        """Process unit of an equipment or process id, or None if unknown."""

    def products_of(self, process_id: str) -> list[str]:
        """Products made by a process unit."""

    def standby_for(self, equipment_id: str) -> str | None:
        """Standby equipment that can take over, if any."""

    def rules(self) -> Mapping[str, Any]:
        """Decision rules with their thresholds and basis."""


class Planner(Protocol):
    """Proposes tool calls. It has no authority of its own."""

    def next_calls(self, context: QuestionContext, tools: Sequence[ToolSpec],
                   results: Sequence[tuple[ToolCall, ToolResult]]) -> list[ToolCall]:
        """Return the calls to make next, or an empty list when done."""


class ToolProvider(Protocol):
    """Implements tools. Only the gateway calls it."""

    def specs(self) -> Sequence[ToolSpec]:
        """Tools offered by this provider."""

    def invoke(self, tool: str, args: Mapping[str, Any],
               idempotency_key: str | None = None) -> ToolResult:
        """Run a tool with already validated arguments."""


class ApprovalStore(Protocol):
    """Keeps approval requests."""

    def save(self, request: ApprovalRequest) -> None:
        """Insert or replace a request."""

    def get(self, request_id: str) -> ApprovalRequest | None:
        """Return a request or None."""


class AuditLog(Protocol):
    """Append-only record of what was attempted and what happened."""

    def record(self, *, trace_id: str, actor: str, event: str, tool: str = "",
               args: Mapping[str, Any] | None = None, outcome: str = "",
               detail: str = "", on_behalf_of: str = "") -> None:
        """Append one record or raise AuditUnavailable."""

    def entries(self) -> list[dict[str, Any]]:
        """All records in order."""

    def verify(self) -> tuple[bool, int | None]:
        """Check the chain. Returns (ok, sequence number of the first bad record)."""
