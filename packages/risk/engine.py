"""Phase 2 typed risk engine and append-only decision evidence."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from phase1.risk import RiskContext, RiskDecision, evaluate

POLICY_PATH = Path(__file__).resolve().parents[2] / "metta" / "risk_reasoner.metta"


def policy_hash(path: Path = POLICY_PATH) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_context(facts: dict[str, Any]) -> RiskContext:
    required = {"environment", "instrument", "venue", "decision_time", "desired_target", "current_position", "price", "data_fresh", "data_quality", "kill_plane", "limits", "working_order_count", "policy_version"}
    missing = sorted(required - facts.keys())
    if missing:
        raise ValueError("missing risk facts: " + ", ".join(missing))
    limits = facts["limits"]
    if not isinstance(limits, dict):
        raise ValueError("limits must be an object")
    for key in ("max_target", "max_notional", "max_working_orders", "max_disagreement"):
        if key not in limits:
            raise ValueError(f"missing risk limit: {key}")
    if not isinstance(facts["data_fresh"], bool):
        raise ValueError("data_fresh must be boolean")
    if not isinstance(facts["working_order_count"], int) or isinstance(facts["working_order_count"], bool):
        raise ValueError("working_order_count must be integer")
    if not isinstance(limits["max_working_orders"], int) or isinstance(limits["max_working_orders"], bool):
        raise ValueError("max_working_orders must be integer")
    if not isinstance(facts.get("metta_runtime_available", False), bool):
        raise ValueError("metta_runtime_available must be boolean")
    return RiskContext(
        environment=str(facts["environment"]),
        instrument=str(facts["instrument"]),
        venue=str(facts["venue"]),
        decision_time=str(facts["decision_time"]),
        desired_target=str(facts["desired_target"]),
        current_position=str(facts["current_position"]),
        price=str(facts["price"]),
        data_fresh=facts["data_fresh"],
        data_quality=str(facts["data_quality"]),
        kill_plane=str(facts["kill_plane"]),
        policy_version=str(facts["policy_version"]),
        disagreement=str(facts.get("disagreement", "0")),
        max_target=str(limits["max_target"]),
        max_notional=str(limits["max_notional"]),
        max_disagreement=str(limits["max_disagreement"]),
        working_order_count=facts["working_order_count"],
        max_working_orders=limits["max_working_orders"],
        metta_runtime_available=facts.get("metta_runtime_available", False),
    )


def _integrity(value: dict[str, Any]) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass(frozen=True)
class RiskDecisionRecord:
    decision_id: str
    status: str
    proposed_target: str
    approved_target: str
    limit_snapshot: dict[str, Any]
    policy_version: str
    policy_hash: str
    facts: dict[str, Any]
    reason_codes: tuple[str, ...]
    proof: dict[str, Any]
    expires_at: str
    integrity_hash: str

    @classmethod
    def from_result(cls, decision_id: UUID, context: RiskContext, result: RiskDecision, *, ttl_seconds: int = 30) -> "RiskDecisionRecord":
        facts = asdict(context)
        facts["metta_runtime_available"] = context.metta_runtime_available
        limits = {"max_target": context.max_target, "max_notional": context.max_notional, "max_disagreement": context.max_disagreement, "max_working_orders": context.max_working_orders}
        record = cls(str(decision_id), result.status, context.desired_target, result.approved_target, limits, context.policy_version, policy_hash(), facts, result.reason_codes, {"engine": result.engine, "rules_evaluated": ["environment", "kill_plane", "data_quality", "target_limit", "notional_limit", "disagreement_limit", "working_order_limit"], "explanation": result.explanation}, iso(utc_now() + timedelta(seconds=ttl_seconds)), "")
        payload = asdict(record)
        payload.pop("integrity_hash")
        return cls(**payload, integrity_hash=_integrity(payload))


class EvidenceLog:
    """Append-only JSONL log with a hash chain; no update operation is exposed."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        previous_hash = "GENESIS"
        if self.path.exists():
            with self.path.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        previous_hash = json.loads(line)["event_hash"]
        event = {"event_type": event_type, "recorded_at": iso(utc_now()), "previous_hash": previous_hash, "payload": payload}
        event["event_hash"] = _integrity(event)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
        return event
