"""Append-only paper order, fill, balance, and position ledger."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from packages.execution.contracts import ExecutionIntent, ExecutionResult, ExecutionStatus, decimal


@dataclass(frozen=True)
class LedgerEvent:
    event_type: str
    client_order_id: str
    decision_id: str
    instrument: str
    status: str
    quantity: str
    price: str | None
    fee: str
    reason_code: str | None
    recorded_at: str


class AppendOnlyLedger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.position: dict[str, Decimal] = {}

    def _append(self, event: LedgerEvent) -> LedgerEvent:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(event), sort_keys=True) + "\n")
        if event.status in {ExecutionStatus.FILLED.value, ExecutionStatus.PARTIALLY_FILLED.value}:
            self.position[event.instrument] = self.position.get(event.instrument, Decimal("0")) + Decimal(event.quantity)
        return event

    def record_intent(self, intent: ExecutionIntent, recorded_at: str) -> LedgerEvent:
        delta = decimal(intent.target_position, "target_position") - decimal(intent.current_position, "current_position")
        return self._append(LedgerEvent("order_intent", intent.idempotency_key, str(intent.decision_id), intent.instrument, "intent", format(delta, "f"), intent.reference_price, "0", None, recorded_at))

    def record_result(self, result: ExecutionResult) -> LedgerEvent:
        return self._append(LedgerEvent("execution_result", result.client_order_id, result.decision_id, result.instrument, result.status.value, result.filled_delta, result.fill_price, result.fee, result.reason_code, result.observed_at))

    def snapshot(self) -> dict[str, str]:
        return {instrument: format(position, "f") for instrument, position in self.position.items()}
