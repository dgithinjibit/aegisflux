"""Deterministic paper venue adapter for lifecycle and failure-injection tests."""
from __future__ import annotations

from decimal import Decimal
from datetime import datetime, timezone
from typing import Dict

from .contracts import ExecutionIntent, ExecutionResult, ExecutionStatus, decimal


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class PaperExecutionVenue:
    def __init__(self, *, fee_bps: str = "5", fill_ratio: str = "1", spread_bps: str = "0", slippage_bps: str = "0") -> None:
        self.fee_bps = decimal(fee_bps, "fee_bps")
        self.fill_ratio = decimal(fill_ratio, "fill_ratio")
        self.spread_bps = decimal(spread_bps, "spread_bps")
        self.slippage_bps = decimal(slippage_bps, "slippage_bps")
        if self.fill_ratio < 0 or self.fill_ratio > 1:
            raise ValueError("fill_ratio must be between 0 and 1")
        self._results: Dict[str, ExecutionResult] = {}
        self.connected = True

    def submit(self, intent: ExecutionIntent, *, reject: bool = False, disconnect_after_accept: bool = False) -> ExecutionResult:
        if intent.environment != "paper":
            raise ValueError("paper venue rejects non-paper intent")
        if intent.idempotency_key in self._results:
            return self._results[intent.idempotency_key]
        if not self.connected:
            result = ExecutionResult(intent.idempotency_key, str(intent.decision_id), ExecutionStatus.UNKNOWN, intent.instrument, "0", "0", None, "0", "VENUE_DISCONNECTED", now())
        else:
            current = decimal(intent.current_position, "current_position")
            target = decimal(intent.target_position, "target_position")
            reference = decimal(intent.reference_price, "reference_price")
            delta = target - current
            if reject:
                result = ExecutionResult(intent.idempotency_key, str(intent.decision_id), ExecutionStatus.REJECTED, intent.instrument, format(delta, "f"), "0", None, "0", "PAPER_REJECT_INJECTED", now())
            else:
                fill = delta * self.fill_ratio
                direction = Decimal("1") if fill >= 0 else Decimal("-1")
                executed_price = reference * (Decimal("1") + direction * (self.spread_bps + self.slippage_bps) / Decimal("10000"))
                collar_low = reference * decimal(intent.collar_low, "collar_low")
                collar_high = reference * decimal(intent.collar_high, "collar_high")
                if executed_price < collar_low or executed_price > collar_high:
                    result = ExecutionResult(intent.idempotency_key, str(intent.decision_id), ExecutionStatus.REJECTED, intent.instrument, format(delta, "f"), "0", None, "0", "PRICE_COLLAR_BREACH", now())
                else:
                    fee = abs(fill * executed_price) * self.fee_bps / Decimal("10000")
                    status = ExecutionStatus.FILLED if fill == delta else ExecutionStatus.PARTIALLY_FILLED
                    result = ExecutionResult(intent.idempotency_key, str(intent.decision_id), status, intent.instrument, format(delta, "f"), format(fill, "f"), format(executed_price, "f"), format(fee, "f"), None, now())
                    if disconnect_after_accept:
                        result = ExecutionResult(intent.idempotency_key, str(intent.decision_id), ExecutionStatus.UNKNOWN, intent.instrument, format(delta, "f"), "0", None, "0", "DISCONNECT_AFTER_ACCEPT", now())
        self._results[intent.idempotency_key] = result
        return result

    def recover(self, intent: ExecutionIntent) -> ExecutionResult:
        return self._results.get(intent.idempotency_key) or ExecutionResult(intent.idempotency_key, str(intent.decision_id), ExecutionStatus.UNKNOWN, intent.instrument, "0", "0", None, "0", "NO_LIFECYCLE_RECORD", now())
