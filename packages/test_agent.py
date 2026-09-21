from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from packages.aegisflux.agent import AgentConfig, AgentRuntime, AgentState


class AgentRuntimeTests(unittest.TestCase):
    def signal(self, **overrides):
        value = {
            "decision_id": str(uuid4()),
            "environment": "paper",
            "instrument": "BTC-USD",
            "desired_target": "0.5",
            "status": "proposed",
            "data_snapshot_id": "snapshot-1",
            "model_version": "baseline-v1",
        }
        value.update(overrides)
        return value

    def facts(self, **overrides):
        value = {
            "environment": "paper",
            "instrument": "BTC-USD",
            "venue": "paper",
            "decision_time": "2026-09-21T07:00:00Z",
            "current_position": "0",
            "price": "100",
            "data_fresh": True,
            "data_quality": "accepted",
            "kill_plane": "armed",
            "working_order_count": 0,
            "disagreement": "0.1",
            "limits": {"max_target": "1", "max_notional": "100000", "max_working_orders": 0, "max_disagreement": "0.5"},
        }
        value.update(overrides)
        return value

    def test_paper_cycle_creates_intent_fills_and_reconciles(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = AgentRuntime(directory, AgentConfig(source_commit="test", require_metta_runtime=False))
            self.assertEqual(AgentState.READY, runtime.start().state)
            result = runtime.run_once(self.signal(), self.facts())
            self.assertEqual("approved", result["decision"]["status"])
            self.assertEqual("filled", result["execution"]["status"])
            self.assertEqual("matched", result["reconciliation"]["status"])
            self.assertEqual(AgentState.READY, runtime.snapshot().state)
            self.assertTrue(Path(directory, "agent-evidence.jsonl").exists())
            self.assertTrue(Path(directory, "ledger.jsonl").exists())

    def test_live_environment_is_blocked_before_cycle(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = AgentRuntime(directory, AgentConfig(environment="live"))
            snapshot = runtime.start()
            self.assertEqual(AgentState.BLOCKED, snapshot.state)
            self.assertEqual("ENVIRONMENT_NOT_PAPER", snapshot.blocked_reason)

    def test_stale_data_never_creates_execution_intent(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = AgentRuntime(directory)
            runtime.start()
            result = runtime.run_once(self.signal(), self.facts(data_fresh=False))
            self.assertEqual("blocked", result["decision"]["status"])
            self.assertIsNone(result["execution"])
            self.assertEqual(AgentState.READY, runtime.snapshot().state)

    def test_unknown_outcome_blocks_until_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = AgentRuntime(directory, AgentConfig(require_metta_runtime=False))
            runtime.start()
            runtime.venue.connected = False
            result = runtime.run_once(self.signal(), self.facts())
            self.assertEqual("unknown", result["execution"]["status"])
            self.assertEqual("blocked", result["reconciliation"]["status"])
            self.assertEqual(AgentState.BLOCKED, runtime.snapshot().state)
            self.assertEqual("UNKNOWN_ORDER_OUTCOME", runtime.snapshot().blocked_reason)

    def test_restart_during_cycle_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = AgentRuntime(directory)
            runtime.start()
            state_path = Path(directory, "agent-state.json")
            state_path.write_text(json.dumps({"state": "running", "blocked_reason": None, "last_event_hash": "x"}))
            restored = AgentRuntime(directory)
            self.assertEqual(AgentState.BLOCKED, restored.snapshot().state)
            self.assertEqual("RESTART_DURING_CYCLE", restored.snapshot().blocked_reason)

    def test_production_mode_blocks_without_pinned_metta_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = AgentRuntime(directory)
            runtime.start()
            result = runtime.run_once(self.signal(), self.facts())
            self.assertEqual("blocked", result["decision"]["status"])
            self.assertIn("METTA_RUNTIME_UNAVAILABLE", result["decision"]["reason_codes"])
            self.assertIsNone(result["execution"])


if __name__ == "__main__":
    unittest.main()
