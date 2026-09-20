from decimal import Decimal
import tempfile
import unittest
from pathlib import Path

from phase1.market_data import normalize_history_payload
from phase1.paper import PaperVenue
from phase1.quant_baseline import generate
from phase1.replay import fixture_from_history, load_fixture, snapshot_digest
from phase1.risk import RiskContext, evaluate
from phase1.websocket_contract import parse_message, subscription


class Phase1Tests(unittest.TestCase):
    def payload(self):
        return {"symbol": "BTC", "points": [{"t": f"2026-09-20T00:{minute:02d}:00Z", "price": str(100 + minute)} for minute in range(10)]}

    def test_normalization_accepts_decimal_strings_and_is_replayable(self):
        points, issues = normalize_history_payload(self.payload(), "https://example.test/history", "2026-09-20T01:00:00Z")
        self.assertEqual([], issues)
        self.assertEqual("100", points[0].price)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.jsonl"
            fixture_from_history(points, path)
            restored = load_fixture(path)
            self.assertEqual(snapshot_digest(points), snapshot_digest(restored))

    def test_normalization_quarantines_out_of_order_point(self):
        payload = self.payload()
        payload["points"][4], payload["points"][5] = payload["points"][5], payload["points"][4]
        points, issues = normalize_history_payload(payload, "https://example.test/history")
        self.assertEqual(9, len(points))
        self.assertTrue(any(issue.code == "invalid_point" for issue in issues))

    def test_risk_fails_closed_for_stale_data_wrong_environment_and_kill(self):
        decision = evaluate(RiskContext("testnet", "BTC", "0.2", "100", "0", venue="testnet", decision_time="2026-09-20T17:00:00Z", data_fresh=False, kill_plane="global-stop"))
        self.assertEqual("blocked", decision.status)
        self.assertIn("ENVIRONMENT_NOT_PAPER", decision.reason_codes)
        self.assertIn("STALE_DATA", decision.reason_codes)
        self.assertIn("KILL_PLANE_ACTIVE", decision.reason_codes)

    def test_risk_approves_only_bounded_paper_target(self):
        decision = evaluate(RiskContext("paper", "BTC", "0.2", "100", "0", venue="paper", decision_time="2026-09-20T17:00:00Z"))
        self.assertEqual("approved", decision.status)
        self.assertEqual("0.2", decision.approved_target)

    def test_risk_blocks_when_metta_runtime_is_required_but_missing(self):
        decision = evaluate(RiskContext("paper", "BTC", "0.2", "100", "0", venue="paper", decision_time="2026-09-20T17:00:00Z"), require_metta_runtime=True)
        self.assertEqual("blocked", decision.status)
        self.assertIn("METTA_RUNTIME_UNAVAILABLE", decision.reason_codes)

    def test_quant_baseline_is_deterministic_and_paper_only(self):
        points, issues = normalize_history_payload(self.payload(), "https://example.test/history")
        self.assertFalse(issues)
        first = generate(points)
        second = generate(points)
        self.assertEqual(first, second)
        self.assertEqual("paper", first[0]["environment"])
        self.assertEqual("proposed", first[0]["status"])

    def test_paper_venue_records_fee_and_fill(self):
        venue = PaperVenue()
        event = venue.submit("BTC", Decimal("0.2"), Decimal("100"), "decision-1")
        self.assertEqual("filled", event["status"])
        self.assertEqual("0.01", event["fee"])
        self.assertEqual("0.2", venue.snapshot()["position"])

    def test_public_websocket_contract_is_credential_free_and_strict(self):
        self.assertEqual({"type": "subscribe", "topics": ["price_candles"]}, subscription(["price_candles"]))
        message = parse_message({"type": "price_candles", "timestamp": 100, "topics": ["price_candles"], "data": []})
        self.assertEqual("price_candles", message.message_type)
        with self.assertRaises(ValueError):
            subscription(["private_orders"])


if __name__ == "__main__":
    unittest.main()
