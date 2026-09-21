"""Deterministic local replay primitives for AegisFlux paper runs."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Iterator

from .market_data import MarketPoint, load_jsonl, write_jsonl


def replay(points: Iterable[MarketPoint]) -> Iterator[MarketPoint]:
    ordered = list(points)
    previous = None
    for point in ordered:
        if previous is not None and point.event_time < previous:
            raise ValueError("replay input must be chronological")
        previous = point.event_time
        yield point


def snapshot_digest(points: Iterable[MarketPoint]) -> str:
    encoded = "\n".join(json.dumps(asdict(point), sort_keys=True, separators=(",", ":")) for point in points)
    return hashlib.sha256(encoded.encode()).hexdigest()


def prices_by_symbol(points: Iterable[MarketPoint]) -> dict[str, list[tuple[str, Decimal]]]:
    result: dict[str, list[tuple[str, Decimal]]] = {}
    for point in replay(points):
        result.setdefault(point.symbol, []).append((point.event_time, Decimal(point.price)))
    return result


def fixture_from_history(points: Iterable[MarketPoint], path: str | Path) -> dict[str, str | int]:
    materialized = list(replay(points))
    write_jsonl(materialized, path)
    return {"path": str(path), "records": len(materialized), "snapshot_id": snapshot_digest(materialized)}


def load_fixture(path: str | Path) -> list[MarketPoint]:
    return list(replay(load_jsonl(path)))
