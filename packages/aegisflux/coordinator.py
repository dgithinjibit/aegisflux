"""Bounded AegisFlux decision coordinator.

The coordinator does not call a venue and cannot modify risk results. It only
connects a validated signal proposal to typed risk evaluation and evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from packages.risk.engine import EvidenceLog, RiskDecisionRecord, validate_context
from phase1.risk import evaluate


@dataclass(frozen=True)
class RunBudget:
    timeout_ms: int = 5000
    cost_units: int = 100
    max_depth: int = 1
    max_children: int = 0


@dataclass(frozen=True)
class RunRequest:
    environment: str
    source_commit: str
    policy_version: str
    budget: RunBudget = RunBudget()
    depth: int = 0
    child_count: int = 0
    require_metta_runtime: bool = False


class AegisFluxCoordinator:
    def __init__(self, evidence_path: str | Path) -> None:
        self.evidence = EvidenceLog(evidence_path)

    def create_run(self, request: RunRequest) -> tuple[UUID, UUID]:
        if request.environment != "paper":
            raise ValueError("AegisFlux coordinator is paper-only until testnet gates pass")
        if request.depth > request.budget.max_depth:
            raise ValueError("delegation depth budget exceeded")
        if request.child_count > request.budget.max_children:
            raise ValueError("delegation child budget exceeded")
        if request.budget.timeout_ms <= 0 or request.budget.cost_units <= 0:
            raise ValueError("run budget must be positive")
        run_id, request_id = uuid4(), uuid4()
        self.evidence.append("run_requested", {"run_id": str(run_id), "request_id": str(request_id), "environment": request.environment, "source_commit": request.source_commit, "policy_version": request.policy_version, "budget": request.budget.__dict__})
        return run_id, request_id

    def evaluate_signal(self, request: RunRequest, signal: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
        run_id, request_id = self.create_run(request)
        required_signal = ("decision_id", "instrument", "desired_target", "status", "data_snapshot_id", "model_version")
        missing = [field for field in required_signal if field not in signal]
        if missing:
            raise ValueError("signal missing required fields: " + ", ".join(missing))
        if signal["status"] != "proposed":
            raise ValueError("only proposed signals can enter risk evaluation")
        if facts.get("instrument") != signal["instrument"]:
            raise ValueError("signal and risk instrument mismatch")
        facts = dict(facts)
        facts["desired_target"] = signal["desired_target"]
        facts["policy_version"] = request.policy_version
        context = validate_context(facts)
        result = evaluate(context, require_metta_runtime=request.require_metta_runtime)
        if not _is_uuid(signal["decision_id"]):
            raise ValueError("signal decision_id must be a UUID")
        decision_id = UUID(signal["decision_id"])
        record = RiskDecisionRecord.from_result(decision_id, context, result)
        self.evidence.append("risk_decision", {"run_id": str(run_id), "request_id": str(request_id), "signal": signal, "decision": record.__dict__})
        return {"run_id": str(run_id), "request_id": str(request_id), "decision": record.__dict__}


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
        return True
    except (ValueError, TypeError, AttributeError):
        return False
