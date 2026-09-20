# Phase 1 local replay and paper simulation

The local harness is deterministic and paper-only. It uses the public True Markets historical price endpoint to capture decimal-string points into an immutable JSONL fixture. It then replays the fixture, produces a transparent momentum and volatility-eligibility proposal, evaluates the fail-closed risk reference engine, and fills a local paper venue with an explicit fee.

## Capture a fixture

```bash
python3 -m phase1.cli fetch \
  --symbol BTC \
  --window 1d \
  --resolution 5m \
  --asset-class spot \
  --output data/replay/btc-1d-5m.jsonl
```

The command exits non-zero if any response points are quarantined. It does not repair malformed, duplicate, or out-of-order points.

## Replay and inspect signals

```bash
python3 -m phase1.cli replay --input data/replay/btc-1d-5m.jsonl
```

Every proposal contains the replay snapshot digest, model version, feature version, component scores, disagreement, decision time, and paper environment. It is a signal proposal, not an order.

## Run the paper venue

```bash
python3 -m phase1.cli simulate \
  --input data/replay/btc-1d-5m.jsonl \
  --fee-bps 5 \
  --max-notional 100000
```

The paper venue records target, delta, fill price, notional, fee, cash, position, and a stable client order ID. It does not contact True Markets and cannot create a venue order.

## Risk and MeTTa review boundary

`phase1/risk.py` is the explicit reference evaluator because this environment has no installed MeTTa runtime. It blocks non-paper environments, stale or quarantined data, active kill states, malformed facts, target and notional violations, and missing MeTTa runtime when strict runtime mode is requested. `metta/risk_reasoner.metta` is the versioned policy source. A pinned MeTTa runtime must pass parity and failure-injection tests before it can become an approval authority.

## Gateway behavior

`GET /api/v1/market/prices` now uses the public True Markets REST candle endpoint and returns a read-only snapshot. `POST /api/v1/trade/execute` is intentionally disabled and returns `EXECUTION_DISABLED`; it cannot sign, submit, or route an order. Authenticated True Markets gateway integration is a later testnet phase.
