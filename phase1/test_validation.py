from __future__ import annotations

import unittest
from decimal import Decimal

from phase1.market_data import MarketPoint
from phase1.validation import calibrate, disagreement, eligible_at, leakage_issues, proposal_at, walk_forward, WalkForwardConfig


class ValidationTests(unittest.TestCase):
    def points(self, count=30, delayed_index=None):
        result = []
        for index in range(count):
            event = f"2026-09-20T00:{index:02d}:00Z"
            available = f"2026-09-20T00:{index:02d}:00Z" if index != delayed_index else "2026-09-20T02:00:00Z"
            result.append(MarketPoint(f"event-{index}", "BTC", event, available, str(100 + index), "test", "spot", "fixture", "snapshot"))
        return result

    def test_availability_filter_and_leakage_issue(self):
        points = self.points(10, delayed_index=5)
        eligible = eligible_at(points, "2026-09-20T00:05:00Z")
        self.assertEqual(5, len(eligible))
        issues = leakage_issues(points, "2026-09-20T00:05:00Z")
        self.assertEqual(["event-5"], [item["event_id"] for item in issues])

    def test_future_append_does_not_change_prior_proposal(self):
        points = self.points(12)
        before = proposal_at(points[:10], "2026-09-20T00:09:00Z", minimum_points=8)
        after = proposal_at(points, "2026-09-20T00:09:00Z", minimum_points=8)
        self.assertEqual(before, after)

    def test_walk_forward_emits_folds_and_blocks_late_data(self):
        folds = walk_forward(self.points(30), WalkForwardConfig(train_size=10, test_size=5, min_train_points=8))
        self.assertEqual(4, len(folds))
        self.assertTrue(all(fold.status == "accepted" for fold in folds))
        blocked = walk_forward(self.points(30, delayed_index=9), WalkForwardConfig(train_size=10, test_size=5, min_train_points=8))
        self.assertEqual("blocked", blocked[0].status)
        self.assertIn("AVAILABLE_AFTER_DECISION", blocked[0].reason_codes)

    def test_calibration_is_diagnostic_and_fails_closed_when_small(self):
        small = calibrate(["0.1", "0.2"], [1, 0], min_samples=3)
        self.assertEqual("insufficient_data", small.status)
        full = calibrate(["0"] * 20, [0, 1] * 10, min_samples=20)
        self.assertEqual("diagnostic_only", full.status)
        self.assertEqual("none", full.approval_effect)
        self.assertIsNotNone(full.brier_score)

    def test_disagreement_uses_weighted_mad_and_threshold(self):
        evidence = disagreement({"components": [{"factor": "a", "score": "1", "weight": "0.75"}, {"factor": "b", "score": "-1", "weight": "0.25"}]}, threshold="0.5")
        self.assertEqual("weighted-mad-v1", evidence.version)
        self.assertEqual("0.75", evidence.weighted_mad)
        self.assertEqual("blocked", evidence.status)


if __name__ == "__main__":
    unittest.main()
