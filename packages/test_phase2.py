from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from packages.aegisflux.coordinator import AegisFluxCoordinator, RunBudget, RunRequest
from packages.risk.engine import policy_hash, validate_context


class Phase2Tests(unittest.TestCase):
    def facts(self, **overrides):
        facts = {
            "environment": "paper",
            "instrument": "BTC",
            "venue": "paper",
            "decision_time": "2026-09-20T17:00:00Z",
            "desired_target": "0.2",
            "current_position": "0",
            "price": "100",
            "data_fresh": True,
            "data_quality": "accepted",
            "kill_plane": "armed",
            "working_order_count": 0,
            "policy_version": "metta-risk-v1",
            "disagreement": "0.1",
            "limits": {"max_target": "1", "max_notional": "100000", "max_working_orders": 0, "max_disagreement": "0.5"},
        }
        facts.update(overrides)
        return facts

    def signal(self, **overrides):
        signal = {
            "decision_id": str(uuid4()),
            "instrument": "BTC",
            "desired_target": "0.2",
            "status": "proposed",
            "data_snapshot_id": "snapshot-1",
            "model_version": "baseline-v1",
        }
        signal.update(overrides)
        return signal

    def request(self, **overrides):
        values = {"environment": "paper", "source_commit": "abcdef1234567", "policy_version": "metta-risk-v1"}
        values.update(overrides)
        return RunRequest(**values)

    def test_coordinator_records_immutable_evidence_for_approved_decision(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.jsonl"
            result = AegisFluxCoordinator(path).evaluate_signal(self.request(), self.signal(), self.facts())
            decision = result["decision"]
            self.assertEqual("approved", decision["status"])
            self.assertEqual(64, len(decision["policy_hash"]))
            self.assertEqual(64, len(decision["integrity_hash"]))
            events = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(["run_requested", "risk_decision"], [event["event_type"] for event in events])
            self.assertEqual(events[0]["event_hash"], events[1]["previous_hash"])

    def test_coordinator_blocks_active_kill_plane(self):
        with tempfile.TemporaryDirectory() as directory:
            result = AegisFluxCoordinator(Path(directory) / "evidence.jsonl").evaluate_signal(self.request(), self.signal(), self.facts(kill_plane="global-stop"))
            self.assertEqual("blocked", result["decision"]["status"])
            self.assertIn("KILL_PLANE_ACTIVE", result["decision"]["reason_codes"])

    def test_context_rejects_missing_and_malformed_typed_facts(self):
        with self.assertRaises(ValueError):
            validate_context(self.facts(data_fresh="false"))
        with self.assertRaises(ValueError):
            validate_context({"environment": "paper"})

    def test_delegation_budget_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            coordinator = AegisFluxCoordinator(Path(directory) / "evidence.jsonl")
            with self.assertRaises(ValueError):
                coordinator.create_run(self.request(budget=RunBudget(max_depth=0), depth=1))
            with self.assertRaises(ValueError):
                coordinator.create_run(self.request(budget=RunBudget(max_children=0), child_count=1))

    def test_policy_source_is_hashed(self):
        self.assertEqual(64, len(policy_hash()))


if __name__ == "__main__":
    unittest.main()
