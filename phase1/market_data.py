"""Public True Markets market-data ingestion for paper and replay environments."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class MarketPoint:
    event_id: str
    symbol: str
    event_time: str
    available_at: str
    price: str
    venue: str
    asset_class: str
    source_url: str
    source_snapshot_id: str


@dataclass(frozen=True)
class NormalizationIssue:
    code: str
    detail: str


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("timestamp must be a non-empty ISO-8601 string")
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _decimal_string(value: Any) -> str:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("price must be a decimal") from exc
    if not number.is_finite() or number <= 0:
        raise ValueError("price must be finite and positive")
    return format(number, "f")


def normalize_history_payload(payload: dict[str, Any], source_url: str, available_at: str | None = None) -> tuple[list[MarketPoint], list[NormalizationIssue]]:
    """Normalize the documented {symbol, points:[{t, price}]} response.

    Invalid, duplicate, or out-of-order points are quarantined as issues. They are
    never silently sorted or repaired because replay must preserve source evidence.
    """
    received = available_at or utc_now()
    symbol = payload.get("symbol")
    points = payload.get("points")
    issues: list[NormalizationIssue] = []
    accepted: list[MarketPoint] = []
    if not isinstance(symbol, str) or not symbol.strip():
        return [], [NormalizationIssue("missing_symbol", "response did not contain a symbol")]
    if not isinstance(points, list):
        return [], [NormalizationIssue("missing_points", "response did not contain a points array")]
    previous_time: str | None = None
    seen: set[tuple[str, str]] = set()
    source_snapshot_id = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]
    for index, point in enumerate(points):
        try:
            event_time = _parse_timestamp(point["t"])
            price = _decimal_string(point["price"])
            key = (event_time, price)
            if key in seen:
                raise ValueError("duplicate point")
            if previous_time is not None and event_time <= previous_time:
                raise ValueError("points are not strictly increasing")
            seen.add(key)
            previous_time = event_time
            event_id = hashlib.sha256(f"{symbol}|{event_time}|{price}|{source_snapshot_id}".encode()).hexdigest()[:32]
            accepted.append(MarketPoint(event_id, symbol.upper(), event_time, received, price, "true-markets", str(payload.get("asset_class", "spot")), source_url, source_snapshot_id))
        except (KeyError, TypeError, ValueError) as exc:
            issues.append(NormalizationIssue("invalid_point", f"index {index}: {exc}"))
    return accepted, issues


def fetch_history(symbol: str, window: str = "7d", resolution: str = "5m", asset_class: str = "spot", base_url: str | None = None, timeout: float = 15.0) -> tuple[list[MarketPoint], list[NormalizationIssue]]:
    base = (base_url or os.getenv("TRUE_MARKETS_MARKET_DATA_URL", "https://api.truemarkets.co")).rstrip("/")
    query = urlencode({"symbol": symbol, "window": window, "resolution": resolution, "asset_class": asset_class})
    url = f"{base}/v1/defi/market/prices/history?{query}"
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "omegaclaw-phase1/0.1"})
    with urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    return normalize_history_payload(payload, url)


def write_jsonl(points: Iterable[MarketPoint], path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        for point in points:
            handle.write(json.dumps(asdict(point), sort_keys=True) + "\n")


def load_jsonl(path: str | Path) -> list[MarketPoint]:
    points: list[MarketPoint] = []
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
                points.append(MarketPoint(**value))
            except (json.JSONDecodeError, TypeError) as exc:
                raise ValueError(f"invalid replay record at line {line_number}: {exc}") from exc
    return points
