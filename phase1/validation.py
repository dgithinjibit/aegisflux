"""Research validation artifacts for the paper-only quant baseline.

This module never approves an order. It produces evidence about temporal
eligibility, walk-forward behavior, calibration, and component disagreement.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from typing import Iterable, Sequence

from .market_data import MarketPoint
from .quant_baseline import generate
from .replay import snapshot_digest

VALIDATION_VERSION = "walk-forward-v1"
DISAGREEMENT_VERSION = "weighted-mad-v1"


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@dataclass(frozen=True)
class WalkForwardConfig:
    train_size: int = 20
    test_size: int = 5
    horizon: int = 1
    embargo: int = 0
    min_train_points: int = 8


@dataclass(frozen=True)
class WalkForwardFold:
    fold_id: str
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    train_snapshot_id: str
    test_records: int
    proposal_ids: tuple[str, ...]
    eligible_records: int
    status: str
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class CalibrationResult:
    status: str
    method: str
    samples: int
    brier_score: str | None
    bins: tuple[dict[str, str | int], ...]
    approval_effect: str = "none"


@dataclass(frozen=True)
class DisagreementEvidence:
    version: str
    components: tuple[dict[str, str], ...]
    weighted_mean: str
    weighted_mad: str
    threshold: str
    status: str


def eligible_at(points: Iterable[MarketPoint], decision_time: str) -> list[MarketPoint]:
    """Return only records observable at the decision clock, preserving order."""
    cutoff = _time(decision_time)
    result = []
    for point in points:
        if _time(point.event_time) <= cutoff and _time(point.available_at) <= cutoff:
            result.append(point)
    return result


def leakage_issues(points: Iterable[MarketPoint], decision_time: str) -> list[dict[str, str]]:
    """Report event records that would be hindsight leakage at a decision clock."""
    cutoff = _time(decision_time)
    issues: list[dict[str, str]] = []
    for point in points:
        if _time(point.event_time) <= cutoff and _time(point.available_at) > cutoff:
            issues.append({"event_id": point.event_id, "event_time": point.event_time, "available_at": point.available_at, "reason": "AVAILABLE_AFTER_DECISION"})
    return issues


def proposal_at(points: Iterable[MarketPoint], decision_time: str, *, minimum_points: int = 8) -> dict | None:
    eligible = eligible_at(points, decision_time)
    proposals = generate(eligible, minimum_points=minimum_points, snapshot_id=snapshot_digest(eligible))
    return proposals[-1] if proposals else None


def walk_forward(points: Sequence[MarketPoint], config: WalkForwardConfig = WalkForwardConfig()) -> list[WalkForwardFold]:
    ordered = sorted(points, key=lambda item: item.event_time)
    if config.train_size < config.min_train_points or config.test_size <= 0 or config.horizon <= 0 or config.embargo < 0:
        raise ValueError("invalid walk-forward configuration")
    folds: list[WalkForwardFold] = []
    cursor = config.train_size
    fold_number = 0
    while cursor < len(ordered):
        train = ordered[cursor - config.train_size:cursor]
        test_start = cursor + config.embargo
        test = ordered[test_start:test_start + config.test_size]
        if len(train) < config.min_train_points or not test:
            break
        decision_time = train[-1].event_time
        issues = leakage_issues(train, decision_time)
        eligible_train = eligible_at(train, decision_time)
        proposals = generate(eligible_train, minimum_points=config.min_train_points, snapshot_id=snapshot_digest(eligible_train))
        reasons = tuple(issue["reason"] for issue in issues)
        status = "blocked" if issues else "accepted"
        folds.append(WalkForwardFold(str(fold_number), train[0].event_time, train[-1].event_time, test[0].event_time, test[-1].event_time, snapshot_digest(train), len(test), tuple(item["decision_id"] for item in proposals), len(eligible_train), status, reasons))
        fold_number += 1
        cursor += config.test_size
    return folds


def calibrate(scores: Iterable[str | Decimal], labels: Iterable[int], *, min_samples: int = 20, bins: int = 5) -> CalibrationResult:
    score_values = [Decimal(str(score)) for score in scores]
    label_values = [int(label) for label in labels]
    if len(score_values) != len(label_values):
        raise ValueError("scores and labels must have equal length")
    if any(label not in (0, 1) for label in label_values):
        raise ValueError("labels must be binary")
    if len(score_values) < min_samples:
        return CalibrationResult("insufficient_data", "identity-score-to-probability-v1", len(score_values), None, tuple())
    buckets: list[list[tuple[Decimal, int]]] = [[] for _ in range(bins)]
    for score, label in zip(score_values, label_values):
        probability = max(Decimal("0"), min(Decimal("1"), (score + Decimal("1")) / Decimal("2")))
        index = min(bins - 1, int(probability * bins))
        buckets[index].append((probability, label))
    brier = sum((((score + Decimal("1")) / Decimal("2") - Decimal(label)) ** 2 for score, label in zip(score_values, label_values)), Decimal("0")) / Decimal(len(score_values))
    output = []
    for index, bucket in enumerate(buckets):
        if bucket:
            output.append({"bin": index, "samples": len(bucket), "mean_predicted": format(sum(item[0] for item in bucket) / Decimal(len(bucket)), "f"), "observed_rate": format(sum(Decimal(item[1]) for item in bucket) / Decimal(len(bucket)), "f")})
    return CalibrationResult("diagnostic_only", "identity-score-to-probability-v1", len(score_values), format(brier, "f"), tuple(output))


def disagreement(proposal: dict, threshold: str = "0.5") -> DisagreementEvidence:
    raw = proposal.get("components", [])
    if not raw:
        return DisagreementEvidence(DISAGREEMENT_VERSION, tuple(), "0", "0", threshold, "blocked")
    components = tuple({"factor": str(item["factor"]), "score": str(item["score"]), "weight": str(item["weight"])} for item in raw)
    weights = [Decimal(item["weight"]) for item in components]
    scores = [Decimal(item["score"]) for item in components]
    total_weight = sum(weights, Decimal("0"))
    if total_weight <= 0:
        return DisagreementEvidence(DISAGREEMENT_VERSION, components, "0", "0", threshold, "blocked")
    mean = sum((score * weight for score, weight in zip(scores, weights)), Decimal("0")) / total_weight
    mad = sum((abs(score - mean) * weight for score, weight in zip(scores, weights)), Decimal("0")) / total_weight
    return DisagreementEvidence(DISAGREEMENT_VERSION, components, format(mean, "f"), format(mad, "f"), threshold, "blocked" if mad > Decimal(threshold) else "accepted")
