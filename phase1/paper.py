"""Local paper venue for replay and failure-injection testing."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from decimal import Decimal
from hashlib import sha256
from typing import Any


@dataclass
class PaperAccount:
    cash: Decimal = Decimal("100000")
    position: Decimal = Decimal("0")
    fees_paid: Decimal = Decimal("0")


class PaperVenue:
    def __init__(self, fee_bps: Decimal = Decimal("5")) -> None:
        self.fee_bps = fee_bps
        self.account = PaperAccount()
        self.events: list[dict[str, Any]] = []

    def submit(self, instrument: str, target: Decimal, price: Decimal, decision_id: str) -> dict[str, Any]:
        if price <= 0:
            raise ValueError("paper fill price must be positive")
        client_order_id = sha256(f"{decision_id}|{instrument}|{target}|{price}".encode()).hexdigest()[:24]
        delta = target - self.account.position
        notional = abs(delta * price)
        fee = notional * self.fee_bps / Decimal("10000")
        if delta > 0:
            self.account.cash -= delta * price + fee
        else:
            self.account.cash += abs(delta) * price - fee
        self.account.position = target
        self.account.fees_paid += fee
        event = {
            "client_order_id": client_order_id,
            "decision_id": decision_id,
            "instrument": instrument,
            "status": "filled",
            "delta": format(delta, "f"),
            "target": format(target, "f"),
            "fill_price": format(price, "f"),
            "notional": format(notional, "f"),
            "fee": format(fee, "f"),
            "cash": format(self.account.cash, "f"),
            "position": format(self.account.position, "f"),
        }
        self.events.append(event)
        return event

    def snapshot(self) -> dict[str, str]:
        return {key: format(value, "f") for key, value in asdict(self.account).items()}
