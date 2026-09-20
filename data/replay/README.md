# Replay fixtures

`btc-1d-5m.jsonl` was captured from the public True Markets endpoint:

`GET https://api.truemarkets.co/v1/defi/market/prices/history?symbol=BTC&window=1d&resolution=5m&asset_class=spot`

The fixture contains timestamped BTC spot price points with decimal-string prices. It is for deterministic local replay and paper simulation only. It is not an execution feed, account ledger, or statement about current market conditions after capture.

Regenerate it with:

```bash
python3 -m phase1.cli fetch --symbol BTC --window 1d --resolution 5m --asset-class spot --output data/replay/btc-1d-5m.jsonl
```
