"""Pure contract helpers for the public True Markets market-data WebSocket."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

PUBLIC_TOPICS = frozenset({"all", "price_candles", "trending_assets", "surging_assets", "reference_prices"})


@dataclass(frozen=True)
class PublicMessage:
    message_type: str
    timestamp: int
    topics: tuple[str, ...]
    data: Any


def subscription(topics: list[str], action: str = "subscribe") -> dict[str, Any]:
    if action not in {"subscribe", "unsubscribe"}:
        raise ValueError("action must be subscribe or unsubscribe")
    if not topics or any(topic not in PUBLIC_TOPICS for topic in topics):
        raise ValueError("topics must be non-empty documented public topics")
    return {"type": action, "topics": topics}


def parse_message(payload: dict[str, Any]) -> PublicMessage:
    message_type = payload.get("type")
    timestamp = payload.get("timestamp")
    topics = payload.get("topics", [])
    if not isinstance(message_type, str) or not isinstance(timestamp, int) or not isinstance(topics, list):
        raise ValueError("message requires string type, integer timestamp, and topics array")
    if message_type not in {"price_candles", "trending_assets", "surging_assets", "reference_prices", "orderbook", "subscribe", "unsubscribe", "error"}:
        raise ValueError(f"unsupported public message type: {message_type}")
    if any(not isinstance(topic, str) for topic in topics):
        raise ValueError("topics must contain strings")
    if message_type == "error":
        raise ValueError(str(payload.get("message", "True Markets WebSocket error")))
    return PublicMessage(message_type, timestamp, tuple(topics), payload.get("data"))
