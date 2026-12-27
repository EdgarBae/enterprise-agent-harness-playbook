"""The one place where concrete classes are chosen."""
import json
from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path

from .approvals import FileApprovalStore
from .audit import JsonlAuditLog
from .gateway import ToolGateway
from .identity import DemoIdentityProvider
from .knowledge import JsonKnowledgeStore
from .models import RunLimits
from .planner import RulePlanner
from .policy import RolePolicy
from .ports import Planner
from .providers import MaintenanceProvider, PlanningProvider, WorkOrderProvider
from .runtime import Harness
from .verification import Verifier

ROOT = Path(__file__).resolve().parents[1]


def utc_now() -> datetime:
    """Wall clock used for tokens, approvals and the audit log."""
    return datetime.now(timezone.utc)


def build_identity(state_dir: Path, data_dir: Path = ROOT / "data",
                   clock: Callable[[], datetime] = utc_now) -> DemoIdentityProvider:
    """The demo identity provider. The CLI and tests use it to obtain tokens."""
    return DemoIdentityProvider(data_dir / "directory.json", state_dir / "signing.key", clock)


def build_harness(state_dir: Path, *, data_dir: Path = ROOT / "data",
                  knowledge_path: Path = ROOT / "knowledge" / "ontology.json",
                  clock: Callable[[], datetime] = utc_now, planner: Planner | None = None,
                  limits: RunLimits = RunLimits()) -> Harness:
    """Assemble a harness that keeps its runtime files in state_dir."""
    sources = json.loads((data_dir / "sources.json").read_text(encoding="utf-8"))
    knowledge = JsonKnowledgeStore(knowledge_path, data_dir / "equipment_names.csv")
    policy = RolePolicy(data_dir / "policy.json", knowledge)
    audit = JsonlAuditLog(state_dir / "audit.jsonl", clock)
    providers = [MaintenanceProvider(data_dir, knowledge.aliases()),
                 PlanningProvider(data_dir, knowledge.aliases()),
                 WorkOrderProvider(state_dir / "work_orders.json")]
    return Harness(identity=build_identity(state_dir, data_dir, clock), policy=policy,
                   knowledge=knowledge, planner=planner or RulePlanner(),
                   gateway=ToolGateway(providers, policy, audit),
                   verifier=Verifier(sources["sources"]),
                   approvals=FileApprovalStore(state_dir / "approvals.json"), audit=audit,
                   business_date=date.fromisoformat(sources["virtual_today"]), clock=clock,
                   limits=limits)
