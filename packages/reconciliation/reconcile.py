"""Compare ledger state with paper or venue observations and fail closed."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping

from packages.execution.contracts import ExecutionStatus


class ReconciliationStatus(str, Enum):
    MATCHED = "matched"
    MISMATCH = "mismatch"
    UNKNOWN = "unknown"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ReconciliationResult:
    status: ReconciliationStatus
    instrument: str
    internal_position: str
    observed_position: str | None
    reason_code: str
    recovery_required: bool


def compare(instrument: str, internal_position: str, observed_position: str | None, lifecycle_status: ExecutionStatus) -> ReconciliationResult:
    if lifecycle_status == ExecutionStatus.UNKNOWN or observed_position is None:
        return ReconciliationResult(ReconciliationStatus.BLOCKED, instrument, internal_position, observed_position, "UNKNOWN_ORDER_OUTCOME", True)
    if Decimal(internal_position) != Decimal(observed_position):
        return ReconciliationResult(ReconciliationStatus.MISMATCH, instrument, internal_position, observed_position, "POSITION_MISMATCH", True)
    return ReconciliationResult(ReconciliationStatus.MATCHED, instrument, internal_position, observed_position, "RECONCILED", False)
