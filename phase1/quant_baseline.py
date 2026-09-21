"""Small, deterministic, paper-only quant baseline.

This module emits SignalProposal-shaped research artifacts, never orders. It uses
only timestamped prices available in the replay fixture and intentionally does not
pretend that price history provides liquidity or order-book depth.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, getcontext
from typing import Iterable
from uuid import NAMESPACE_URL, uuid5

from .market_data import MarketPoint
from .replay import prices_by_symbol

getcontext().prec = 28


@dataclass(frozen=True)
class Component:
    factor: str
    score: str
    weight: str
    direction: str


@dataclass(frozen=True)
class SignalProposal:
    decision_id: str
    environment: str
    instrument: str
    decision_time: str
    desired_target: str
    components: tuple[Component, ...]
    disagreement: str
    model_version: str
    feature_version: str
    data_snapshot_id: str
    expected_horizon: str
    expected_edge_bps: None
    missing_data: tuple[str, ...]
    status: str


def _clip(value: Decimal, low: Decimal = Decimal("-1"), high: Decimal = Decimal("1")) -> Decimal:
    return max(low, min(high, value))


def _direction(score: Decimal) -> str:
    return "bullish" if score > Decimal("0.05") else "bearish" if score < Decimal("-0.05") else "neutral"


def generate(points: Iterable[MarketPoint], momentum_window: int = 6, minimum_points: int = 8, snapshot_id: str = "replay-input") -> list[dict]:
    materialized = list(points)
    grouped = prices_by_symbol(materialized)
    proposals: list[dict] = []
    for symbol, series in sorted(grouped.items()):
        series = series[-max(momentum_window + 1, minimum_points):]
        decision_time = series[-1][0] if series else ""
        missing: list[str] = []
        if len(series) < minimum_points:
            missing.append(f"need_{minimum_points}_points_have_{len(series)}")
        if missing:
            momentum = Decimal("0")
            volatility = Decimal("1")
        else:
            start = series[-(momentum_window + 1)][1]
            end = series[-1][1]
            momentum = _clip((end / start) - Decimal("1"))
            returns = [(series[index][1] / series[index - 1][1]) - Decimal("1") for index in range(1, len(series))]
            mean = sum(returns, Decimal("0")) / Decimal(len(returns))
            variance = sum((item - mean) ** 2 for item in returns) / Decimal(len(returns))
            volatility = variance.sqrt()
        volatility_score = _clip(Decimal("0.10") - volatility * Decimal("10"), Decimal("-1"), Decimal("1"))
        target = _clip(momentum * Decimal("0.7") + volatility_score * Decimal("0.3")) if not missing else Decimal("0")
        components = (
            Component("momentum", format(momentum, "f"), "0.7", _direction(momentum)),
            Component("volatility_eligibility", format(volatility_score, "f"), "0.3", _direction(volatility_score)),
        )
        disagreement = abs(momentum - volatility_score) / Decimal("2")
        proposals.append(asdict(SignalProposal(
            decision_id=str(uuid5(NAMESPACE_URL, f"aegisflux:signal:{symbol}:{decision_time}")),
            environment="paper",
            instrument=symbol,
            decision_time=decision_time,
            desired_target=format(target, "f"),
            components=components,
            disagreement=format(_clip(disagreement, Decimal("0"), Decimal("1")), "f"),
            model_version="baseline-v1",
            feature_version="price-only-v1",
            data_snapshot_id=snapshot_id,
            expected_horizon="next-window",
            expected_edge_bps=None,
            missing_data=tuple(missing),
            status="proposed" if not missing else "quarantined",
        )))
    return proposals
