from __future__ import annotations

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from packages.execution.contracts import ExecutionIntent, ExecutionStatus
from packages.execution.paper import PaperExecutionVenue
from packages.kill_plane.plane import KillPlane, KillScope
from packages.ledger.ledger import AppendOnlyLedger
from packages.reconciliation.reconcile import ReconciliationStatus, compare


class Phase3Tests(unittest.TestCase):
    def intent(self, **overrides):
        values = dict(decision_id=uuid4(), instrument="BTC", target_position="0.5", current_position="0", reference_price="100", deadline="2026-09-21T08:00:00Z")
        values.update(overrides)
        return ExecutionIntent.create(**values)

    def test_execution_never_exceeds_target_and_idempotent_retry(self):
        intent = self.intent()
        venue = PaperExecutionVenue(fill_ratio="0.5")
        first = venue.submit(intent)
        retry = venue.submit(intent)
        self.assertEqual(ExecutionStatus.PARTIALLY_FILLED, first.status)
        self.assertEqual(first, retry)
        self.assertEqual(Decimal("0.25"), Decimal(first.filled_delta))
        self.assertLessEqual(abs(Decimal(first.filled_delta)), abs(Decimal(intent.target_position) - Decimal(intent.current_position)))

    def test_collar_breach_rejects_without_fill(self):
        intent = self.intent(collar_low="0.99", collar_high="1.01")
        result = PaperExecutionVenue(spread_bps="200").submit(intent)
        self.assertEqual(ExecutionStatus.REJECTED, result.status)
        self.assertEqual("PRICE_COLLAR_BREACH", result.reason_code)

    def test_disconnect_is_unknown_and_reconciliation_blocks(self):
        intent = self.intent()
        result = PaperExecutionVenue().submit(intent, disconnect_after_accept=True)
        self.assertEqual(ExecutionStatus.UNKNOWN, result.status)
        reconciliation = compare("BTC", "0", None, result.status)
        self.assertEqual(ReconciliationStatus.BLOCKED, reconciliation.status)
        self.assertTrue(reconciliation.recovery_required)

    def test_ledger_is_append_only_and_records_fills(self):
        with tempfile.TemporaryDirectory() as directory:
            intent = self.intent()
            venue = PaperExecutionVenue()
            ledger = AppendOnlyLedger(Path(directory) / "ledger.jsonl")
            ledger.record_intent(intent, "2026-09-21T07:00:00Z")
            result = venue.submit(intent)
            ledger.record_result(result)
            self.assertEqual("0.5", ledger.snapshot()["BTC"])
            self.assertEqual(2, len(Path(directory, "ledger.jsonl").read_text().splitlines()))

    def test_kill_plane_blocks_global_submission_and_requires_cancel_flatten(self):
        plane = KillPlane()
        self.assertTrue(plane.can_submit(strategy="baseline", venue="paper"))
        plane.activate(KillScope.GLOBAL, "operator stop", "operator-1")
        self.assertFalse(plane.can_submit(strategy="baseline", venue="paper"))
        plane.activate(KillScope.CANCEL_FLATTEN, "flatten after global stop", "operator-1")
        self.assertTrue(plane.cancel_all_required())


if __name__ == "__main__":
    unittest.main()
