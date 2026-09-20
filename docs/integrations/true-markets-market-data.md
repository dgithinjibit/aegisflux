# True Markets public market-data integration

## Verified documentation

The official REST market-data service is version 0.11.0. All market-data endpoints are public and require no API key. Prices are returned as strings to preserve decimal precision. The public price service supports current candles, historical points, point-in-time history, batch history, indicators, and ranges.

The verified current-candle endpoint is `GET https://api.truemarkets.co/v1/defi/market/prices?symbol=BTC`. The symbol is an asset symbol such as `BTC`, not the internal `BTC-USD` display symbol. The observed response contains `symbol` and `candles`, with each candle carrying `interval`, `openPrice`, `closePrice`, `highPrice`, and `lowPrice`. The endpoint response does not itself provide an event timestamp, so ingestion records the response receipt time as availability time and treats the result as a snapshot rather than a historical event.

The verified historical endpoint is `GET https://api.truemarkets.co/v1/defi/market/prices/history`. It accepts `symbol`, `window`, `resolution`, and `asset_class`, where `asset_class` is `spot` or `perp`. The observed response contains `asset_id`, `symbol`, `window`, `resolution`, and `points`; each point carries `t` as an ISO-8601 timestamp and `price` as a decimal string. This endpoint is the first source for deterministic replay fixtures.

The official public WebSocket documentation is version 0.0.2. The UAT host is `wss://api.uat.truemarkets.co`; production is `wss://api.truemarkets.co`. The public subscription payload is JSON in the form `{ "type": "subscribe", "topics": ["price_candles"] }`. Documented public topics include `price_candles`, `trending_assets`, `surging_assets`, `reference_prices`, and `all`. The documentation also describes public order-book topics using the `orderbook.{venue}.{pair}` pattern. Messages carry a concrete `topics` value even when subscribed through `all`. The public channels require no key, signature, or other credentials.

## Phase 1 boundary

Phase 1 implements public REST historical ingestion, deterministic JSONL fixtures, local replay, decimal-safe feature calculation, and a WebSocket adapter seam. It does not authenticate, create, sign, execute, cancel, or reconcile venue orders. It does not assume that the public market-data API is an execution or account truth source.

The base URL is configurable through `TRUE_MARKETS_MARKET_DATA_URL`; production is the documented default and UAT can be selected explicitly. Network responses are stored with source URL, request parameters, receipt time, source commit, and raw payload reference. Missing timestamps, malformed decimal values, non-monotonic points, and duplicate points are quarantined rather than repaired silently.

## Source links

- [Market Data Service API](https://docs.truemarkets.co/apis/marketdata/market-data-service-api)
- [Prices](https://docs.truemarkets.co/apis/marketdata/prices)
- [Get price candles by symbol](https://docs.truemarkets.co/apis/marketdata/get-price-candles-by-symbol)
- [Get price history for a symbol](https://docs.truemarkets.co/apis/marketdata/get-price-history-for-a-symbol)
- [Market Data WebSocket](https://docs.truemarkets.co/websocket/marketdata)
- [True Markets Gateway API](https://docs.truemarkets.co/apis/retail/true-markets-gateway-api)

The authenticated gateway is deliberately out of scope for this phase. Its official documentation says it uses JWT bearer authentication and has separate production and UAT base URLs. That adapter will be designed and tested only after the paper harness and risk-control gates are complete.
