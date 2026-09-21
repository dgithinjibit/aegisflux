from __future__ import annotations

import argparse
import json
from decimal import Decimal
from pathlib import Path

from .market_data import fetch_history, write_jsonl
from .paper import PaperVenue
from .quant_baseline import generate
from .replay import load_fixture, snapshot_digest
from .risk import RiskContext, decision_json, evaluate
from packages.aegisflux.coordinator import AegisFluxCoordinator, RunRequest


def cmd_fetch(args: argparse.Namespace) -> int:
    points, issues = fetch_history(args.symbol, args.window, args.resolution, args.asset_class, args.base_url)
    write_jsonl(points, args.output)
    print(json.dumps({"output": str(args.output), "records": len(points), "issues": [issue.__dict__ for issue in issues]}, indent=2))
    return 0 if not issues else 2


def cmd_replay(args: argparse.Namespace) -> int:
    points = load_fixture(args.input)
    proposals = generate(points, snapshot_id=snapshot_digest(points))
    print(json.dumps({"input": str(args.input), "records": len(points), "signals": proposals}, indent=2))
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    points = load_fixture(args.input)
    proposals = generate(points, snapshot_id=snapshot_digest(points))
    venue = PaperVenue(Decimal(args.fee_bps))
    decisions = []
    for proposal in proposals:
        latest = next(point for point in reversed(points) if point.symbol == proposal["instrument"])
        context = RiskContext(environment="paper", instrument=proposal["instrument"], desired_target=proposal["desired_target"], price=latest.price, current_position="0", venue="paper", decision_time=proposal["decision_time"], max_notional=args.max_notional, data_fresh=True, data_quality="accepted", kill_plane="armed")
        decision = evaluate(context, require_metta_runtime=False)
        decisions.append({"signal": proposal, "risk": decision_json(decision)})
        if decision.status in {"approved", "reduced"}:
            venue.submit(proposal["instrument"], Decimal(decision.approved_target), Decimal(latest.price), proposal["decision_id"])
    print(json.dumps({"environment": "paper", "decisions": decisions, "venue": {"snapshot": venue.snapshot(), "events": venue.events}}, indent=2))
    return 0


def cmd_coordinate(args: argparse.Namespace) -> int:
    points = load_fixture(args.input)
    snapshot_id = snapshot_digest(points)
    proposals = generate(points, snapshot_id=snapshot_id)
    coordinator = AegisFluxCoordinator(args.evidence)
    request = RunRequest(environment="paper", source_commit=args.source_commit, policy_version="metta-risk-v1")
    results = []
    for proposal in proposals:
        latest = next(point for point in reversed(points) if point.symbol == proposal["instrument"])
        facts = {
            "environment": "paper",
            "instrument": proposal["instrument"],
            "venue": "paper",
            "decision_time": proposal["decision_time"],
            "current_position": "0",
            "price": latest.price,
            "data_fresh": True,
            "data_quality": "accepted" if proposal["status"] == "proposed" else "quarantined",
            "kill_plane": "armed",
            "working_order_count": 0,
            "disagreement": proposal["disagreement"],
            "limits": {"max_target": "1", "max_notional": args.max_notional, "max_working_orders": 0, "max_disagreement": args.max_disagreement},
        }
        results.append(coordinator.evaluate_signal(request, proposal, facts))
    print(json.dumps({"snapshot_id": snapshot_id, "decisions": results, "evidence": str(args.evidence)}, indent=2))
    return 0


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m phase1.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--symbol", default="BTC")
    fetch.add_argument("--window", default="7d")
    fetch.add_argument("--resolution", default="5m")
    fetch.add_argument("--asset-class", default="spot")
    fetch.add_argument("--base-url", default=None)
    fetch.add_argument("--output", type=Path, required=True)
    fetch.set_defaults(func=cmd_fetch)
    replay = sub.add_parser("replay")
    replay.add_argument("--input", type=Path, required=True)
    replay.set_defaults(func=cmd_replay)
    simulate = sub.add_parser("simulate")
    simulate.add_argument("--input", type=Path, required=True)
    simulate.add_argument("--fee-bps", default="5")
    simulate.add_argument("--max-notional", default="100000")
    simulate.set_defaults(func=cmd_simulate)
    coordinate = sub.add_parser("coordinate")
    coordinate.add_argument("--input", type=Path, required=True)
    coordinate.add_argument("--evidence", type=Path, required=True)
    coordinate.add_argument("--source-commit", default="local-replay")
    coordinate.add_argument("--max-notional", default="100000")
    coordinate.add_argument("--max-disagreement", default="0.5")
    coordinate.set_defaults(func=cmd_coordinate)
    return parser


if __name__ == "__main__":
    parsed = parser().parse_args()
    raise SystemExit(parsed.func(parsed))
