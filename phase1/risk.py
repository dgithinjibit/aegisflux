"""Deterministic paper risk controls mirroring the versioned MeTTa policy.

The installed environment has no MeTTa runtime, so this is an explicit reference
implementation, not a claim that MeTTa executed. The production gate must compare
this behavior with a pinned MeTTa runtime before enabling that runtime as an
approval authority.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation
from typing import Any


@dataclass(frozen=True)
class RiskContext:
    environment: str
    instrument: str
    desired_target: str
    price: str
    current_position: str
    venue: str = "paper"
    decision_time: str = ""
    disagreement: str = "0"
    max_target: str = "1"
    max_notional: str = "100000"
    max_disagreement: str = "1"
    working_order_count: int = 0
    max_working_orders: int = 0
    data_fresh: bool = True
    data_quality: str = "accepted"
    kill_plane: str = "armed"
    policy_version: str = "metta-risk-v1"
    metta_runtime_available: bool = False


@dataclass(frozen=True)
class RiskDecision:
    status: str
    approved_target: str
    reason_codes: tuple[str, ...]
    explanation: str
    policy_version: str
    engine: str


def _decimal(value: str, name: str) -> Decimal:
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a decimal") from exc
    if not number.is_finite():
        raise ValueError(f"{name} must be finite")
    return number


def evaluate(context: RiskContext, *, require_metta_runtime: bool = False) -> RiskDecision:
    reasons: list[str] = []
    try:
        target = _decimal(context.desired_target, "desired_target")
        price = _decimal(context.price, "price")
        position = _decimal(context.current_position, "current_position")
        disagreement = _decimal(context.disagreement, "disagreement")
        max_target = _decimal(context.max_target, "max_target")
        max_notional = _decimal(context.max_notional, "max_notional")
        max_disagreement = _decimal(context.max_disagreement, "max_disagreement")
    except ValueError as exc:
        return RiskDecision("blocked", "0", ("MALFORMED_FACT",), str(exc), context.policy_version, "reference-python")
    if context.environment != "paper": reasons.append("ENVIRONMENT_NOT_PAPER")
    if not context.instrument.strip(): reasons.append("MISSING_INSTRUMENT")
    if not context.venue.strip(): reasons.append("MISSING_VENUE")
    if not context.decision_time: reasons.append("MISSING_DECISION_TIME")
    if position.copy_abs() > max_target: reasons.append("POSITION_LIMIT")
    if target.copy_abs() > max_target: reasons.append("TARGET_LIMIT")
    if price <= 0: reasons.append("INVALID_PRICE")
    if context.data_quality != "accepted": reasons.append("DATA_QUALITY_NOT_ACCEPTED")
    if not context.data_fresh: reasons.append("STALE_DATA")
    if context.kill_plane != "armed": reasons.append("KILL_PLANE_ACTIVE")
    if abs(target * price) > max_notional: reasons.append("NOTIONAL_LIMIT")
    if disagreement < 0 or disagreement > max_disagreement: reasons.append("SIGNAL_DISAGREEMENT_LIMIT")
    if context.working_order_count > context.max_working_orders: reasons.append("WORKING_ORDER_LIMIT")
    if require_metta_runtime and not context.metta_runtime_available: reasons.append("METTA_RUNTIME_UNAVAILABLE")
    if reasons:
        return RiskDecision("blocked", "0", tuple(reasons), "Blocked because one or more typed risk facts failed closed: " + ", ".join(reasons), context.policy_version, "reference-python")
    approved = target
    if target.copy_abs() > max_target * Decimal("0.8"):
        approved = (max_target * Decimal("0.8")) if target > 0 else -(max_target * Decimal("0.8"))
        return RiskDecision("reduced", format(approved, "f"), ("TARGET_REDUCED_TO_HEADROOM",), "Reduced to preserve the configured headroom before paper execution.", context.policy_version, "reference-python")
    return RiskDecision("approved", format(approved, "f"), tuple(), "Approved in paper mode after deterministic limits and the MeTTa-equivalent policy checks passed.", context.policy_version, "reference-python")


def decision_json(decision: RiskDecision) -> dict[str, Any]:
    return asdict(decision) | {"reason_codes": list(decision.reason_codes)}
