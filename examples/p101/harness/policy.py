"""Role and unit based authorization with default deny."""
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .models import AccessDecision, Principal, ToolSpec
from .ports import KnowledgeStore

AUDIT_PERMISSION = "read_audit_log"


class RolePolicy:
    """Grants come from the policy file; the unit of a resource comes from the knowledge store."""

    def __init__(self, policy_path: Path, knowledge: KnowledgeStore) -> None:
        self._policy_path = policy_path
        self._knowledge = knowledge

    def authorize(self, principal: Principal, spec: ToolSpec,
                  args: Mapping[str, Any]) -> AccessDecision:
        """Check the role grant first, then the unit scope."""
        if not self._granted(principal, "may_call", spec.name):
            return AccessDecision(False, f"no role grants {spec.name}")
        return self._in_scope(principal, spec, args)

    def authorize_approval(self, principal: Principal, spec: ToolSpec,
                           args: Mapping[str, Any]) -> AccessDecision:
        """Check the approval grant first, then the unit scope."""
        if not self._granted(principal, "may_approve", spec.name):
            return AccessDecision(False, f"no role may approve {spec.name}")
        return self._in_scope(principal, spec, args)

    def authorize_audit_read(self, principal: Principal) -> AccessDecision:
        """Only roles that list the audit permission may read the log."""
        if not self._granted(principal, "may_call", AUDIT_PERMISSION):
            return AccessDecision(False, "no role may read the audit log")
        return AccessDecision(True)

    def _granted(self, principal: Principal, kind: str, name: str) -> bool:
        roles = json.loads(self._policy_path.read_text(encoding="utf-8"))["roles"]
        return any(name in roles.get(role, {}).get(kind, []) for role in principal.roles)

    def _in_scope(self, principal: Principal, spec: ToolSpec,
                  args: Mapping[str, Any]) -> AccessDecision:
        resource = str(args.get(spec.resource_arg, ""))
        unit = self._knowledge.unit_of(resource)
        if unit is None:
            return AccessDecision(False, f"cannot resolve the unit of '{resource}'")
        if unit not in principal.units:
            return AccessDecision(False, f"unit {unit} is outside your scope")
        return AccessDecision(True)
