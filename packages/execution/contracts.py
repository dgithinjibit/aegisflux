"""Phase 3 execution contract; paper-only until the testnet adapter is approved."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from enum import Enum
from hashlib import sha256
from uuid import UUID, uuid4


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


class ExecutionStatus(str, Enum):
    ACCEPTED = "accepted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    REJECTED = "rejected"
    UNKNOWN = "unknown"
    CANCELLED = "cancelled"


def decimal(value: str, name: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a decimal") from exc
    if not parsed.is_finite():
        raise ValueError(f"{name} must be finite")
    return parsed


@dataclass(frozen=True)
class ExecutionIntent:
    decision_id: UUID
    instrument: str
    target_position: str
    current_position: str
    reference_price: str
    order_type: OrderType
    max_slippage_bps: str
    collar_low: str
    collar_high: str
    participation_limit: str
    deadline: str
    idempotency_key: str
    environment: str = "paper"

    @classmethod
    def create(cls, *, decision_id: UUID, instrument: str, target_position: str, current_position: str, reference_price: str, max_slippage_bps: str = "50", collar_low: str = "0.95", collar_high: str = "1.05", participation_limit: str = "1", deadline: str = "") -> "ExecutionIntent":
        if not instrument.strip() or not deadline:
            raise ValueError("instrument and deadline are required")
        target = decimal(target_position, "target_position")
        current = decimal(current_position, "current_position")
        if target < -1 or target > 1:
            raise ValueError("target position must be within [-1, 1]")
        reference = decimal(reference_price, "reference_price")
        if reference <= 0:
            raise ValueError("reference price must be positive")
        low, high = decimal(collar_low, "collar_low"), decimal(collar_high, "collar_high")
        if low <= 0 or high < low:
            raise ValueError("invalid price collar")
        key = sha256(f"{decision_id}|{instrument}|{target}|{current}|{reference}|{deadline}".encode()).hexdigest()
        return cls(decision_id, instrument, target_position, current_position, reference_price, OrderType.MARKET, max_slippage_bps, collar_low, collar_high, participation_limit, deadline, key)


@dataclass(frozen=True)
class ExecutionResult:
    client_order_id: str
    decision_id: str
    status: ExecutionStatus
    instrument: str
    requested_delta: str
    filled_delta: str
    fill_price: str | None
    fee: str
    reason_code: str | None
    observed_at: str
