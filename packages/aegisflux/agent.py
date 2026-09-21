"""Bounded AegisFlux agent runtime.

The runtime is deliberately not a general autonomous trader. It coordinates one
paper decision cycle at a time and delegates authority to typed risk, paper
execution, ledger, reconciliation, and kill-plane components.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID

from packages.execution.contracts import ExecutionIntent, ExecutionStatus
from packages.execution.paper import PaperExecutionVenue
from packages.kill_plane.plane import KillPlane, KillScope
from packages.ledger.ledger import AppendOnlyLedger
from packages.reconciliation.reconcile import ReconciliationStatus, compare
from packages.risk.engine import EvidenceLog

from .coordinator import AegisFluxCoordinator, RunBudget, RunRequest


class AgentState(str, Enum):
    STOPPED = "stopped"
    READY = "ready"
    RUNNING = "running"
    BLOCKED = "blocked"


class Capability(str, Enum):
    READ_NORMALIZED_MARKET_DATA = "read_normalized_market_data"
    REQUEST_QUANT_SIGNAL = "request_quant_signal"
    REQUEST_RISK_DECISION = "request_risk_decision"
    CREATE_PAPER_INTENT = "create_paper_intent"
    SUBMIT_PAPER_INTENT = "submit_paper_intent"
    WRITE_EVIDENCE = "write_evidence"
    READ_SECRETS = "read_secrets"
    SUBMIT_VENUE_ORDER = "submit_venue_order"
    OVERRIDE_RISK = "override_risk"


ALLOWED_CAPABILITIES = frozenset({
    Capability.READ_NORMALIZED_MARKET_DATA,
    Capability.REQUEST_QUANT_SIGNAL,
    Capability.REQUEST_RISK_DECISION,
    Capability.CREATE_PAPER_INTENT,
    Capability.SUBMIT_PAPER_INTENT,
    Capability.WRITE_EVIDENCE,
})
FORBIDDEN_CAPABILITIES = frozenset({
    Capability.READ_SECRETS,
    Capability.SUBMIT_VENUE_ORDER,
    Capability.OVERRIDE_RISK,
})


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class AgentConfig:
    environment: str = "paper"
    source_commit: str = "unknown"
    policy_version: str = "metta-risk-v1"
    timeout_ms: int = 5000
    cost_units: int = 100
    max_target: str = "1"
    max_notional: str = "100000"
    max_disagreement: str = "0.5"
    max_working_orders: int = 0
    require_metta_runtime: bool = True


@dataclass(frozen=True)
class AgentSnapshot:
    state: str
    environment: str
    capabilities: tuple[str, ...]
    active_run_id: str | None
    last_event_hash: str | None
    blocked_reason: str | None


class AgentRuntime:
    """One bounded, restartable, paper-only AegisFlux runtime."""

    def __init__(self, root: str | Path, config: AgentConfig = AgentConfig()) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.config = config
        self.evidence = EvidenceLog(self.root / "agent-evidence.jsonl")
        self.coordinator = AegisFluxCoordinator(self.root / "decision-evidence.jsonl")
        self.ledger = AppendOnlyLedger(self.root / "ledger.jsonl")
        self.venue = PaperExecutionVenue()
        self.kill_plane = KillPlane()
        self.state = AgentState.STOPPED
        self.active_run_id: str | None = None
        self.blocked_reason: str | None = None
        self.last_event_hash: str | None = None
        self._restore()

    @property
    def capabilities(self) -> frozenset[Capability]:
        return ALLOWED_CAPABILITIES

    def start(self) -> AgentSnapshot:
        if self.config.environment != "paper":
            return self._block("ENVIRONMENT_NOT_PAPER")
        if self.capabilities & FORBIDDEN_CAPABILITIES:
            return self._block("FORBIDDEN_CAPABILITY_CONFIGURED")
        if self.kill_plane.is_active():
            return self._block("KILL_PLANE_ACTIVE")
        self.state = AgentState.READY
        self.blocked_reason = None
        self._record("agent_started", {"environment": self.config.environment, "capabilities": sorted(item.value for item in self.capabilities)})
        return self.snapshot()

    def stop(self, reason: str, authorized_by: str) -> AgentSnapshot:
        self.kill_plane.activate(KillScope.GLOBAL, reason, authorized_by)
        self.state = AgentState.BLOCKED
        self.blocked_reason = "GLOBAL_STOP"
        self._record("agent_stopped", {"reason": reason, "authorized_by": authorized_by})
        return self.snapshot()

    def run_once(self, signal: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
        if self.state != AgentState.READY:
            raise RuntimeError(f"agent is not ready: {self.state.value}")
        if self.kill_plane.is_active():
            self._block("KILL_PLANE_ACTIVE")
            raise RuntimeError("kill plane is active")
        if signal.get("environment", "paper") != "paper":
            self._block("SIGNAL_ENVIRONMENT_NOT_PAPER")
            raise ValueError("agent accepts paper signals only")
        self.state = AgentState.RUNNING
        request = RunRequest(
            environment="paper",
            source_commit=self.config.source_commit,
            policy_version=self.config.policy_version,
            budget=RunBudget(timeout_ms=self.config.timeout_ms, cost_units=self.config.cost_units),
            require_metta_runtime=self.config.require_metta_runtime,
        )
        self._record("decision_cycle_started", {"signal_id": signal.get("decision_id"), "instrument": signal.get("instrument")})
        decision_result = self.coordinator.evaluate_signal(request, signal, facts)
        decision = decision_result["decision"]
        if decision["status"] not in {"approved", "reduced"}:
            self.state = AgentState.READY
            self._record("decision_blocked", {"decision": decision})
            return {"decision": decision, "execution": None, "reconciliation": None}
        if not self.kill_plane.can_submit(strategy="aegisflux", venue="paper"):
            self.state = AgentState.BLOCKED
            self.blocked_reason = "KILL_PLANE_ACTIVE"
            self._record("execution_blocked", {"reason": self.blocked_reason})
            return {"decision": decision, "execution": None, "reconciliation": None}
        decision_id = UUID(decision["decision_id"])
        price = str(facts["price"])
        intent = ExecutionIntent.create(
            decision_id=decision_id,
            instrument=str(signal["instrument"]),
            target_position=str(decision["approved_target"]),
            current_position=str(facts["current_position"]),
            reference_price=price,
            deadline=decision["expires_at"],
        )
        self.ledger.record_intent(intent, now())
        self._record("execution_intent_created", {"idempotency_key": intent.idempotency_key, "decision_id": str(decision_id), "target": intent.target_position})
        result = self.venue.submit(intent)
        self.ledger.record_result(result)
        status = result.status
        if status == ExecutionStatus.UNKNOWN:
            self.state = AgentState.BLOCKED
            self.blocked_reason = "UNKNOWN_ORDER_OUTCOME"
        else:
            self.state = AgentState.READY
        observed = str(float(facts["current_position"]) + float(result.filled_delta)) if status in {ExecutionStatus.FILLED, ExecutionStatus.PARTIALLY_FILLED} else str(facts["current_position"])
        reconciliation = compare(intent.instrument, observed, observed, status)
        execution = asdict(result)
        execution["status"] = result.status.value
        reconciliation_data = asdict(reconciliation)
        reconciliation_data["status"] = reconciliation.status.value
        self._record("execution_result", {"result": execution, "reconciliation": reconciliation_data})
        return {"decision": decision, "execution": execution, "reconciliation": reconciliation_data}

    def snapshot(self) -> AgentSnapshot:
        return AgentSnapshot(self.state.value, self.config.environment, tuple(sorted(item.value for item in self.capabilities)), self.active_run_id, self.last_event_hash, self.blocked_reason)

    def _block(self, reason: str) -> AgentSnapshot:
        self.state = AgentState.BLOCKED
        self.blocked_reason = reason
        self._record("agent_blocked", {"reason": reason})
        return self.snapshot()

    def _record(self, event_type: str, payload: dict[str, Any]) -> None:
        event = self.evidence.append(event_type, payload)
        self.last_event_hash = event["event_hash"]
        state = {"state": self.state.value, "blocked_reason": self.blocked_reason, "last_event_hash": self.last_event_hash}
        (self.root / "agent-state.json").write_text(json.dumps(state, sort_keys=True), encoding="utf-8")

    def _restore(self) -> None:
        path = self.root / "agent-state.json"
        if not path.exists():
            return
        state = json.loads(path.read_text(encoding="utf-8"))
        self.last_event_hash = state.get("last_event_hash")
        self.blocked_reason = state.get("blocked_reason")
        restored = AgentState(state.get("state", AgentState.STOPPED.value))
        self.state = AgentState.BLOCKED if restored == AgentState.RUNNING else restored
        if restored == AgentState.RUNNING:
            self.blocked_reason = "RESTART_DURING_CYCLE"
