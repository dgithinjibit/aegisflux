import unittest
from quant_adapter import demo_signals
class QuantAdapterTests(unittest.TestCase):
    def test_fixture_has_explainable_signal(self):
        signal = demo_signals(["BTC-USD"])[0]
        self.assertEqual(signal.factor, "momentum")
        self.assertGreater(signal.score, .8)
        self.assertTrue(signal.rationale)
if __name__ == "__main__": unittest.main()
