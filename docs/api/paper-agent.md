# Server-owned paper-agent API

The Rust gateway owns paper-agent state and paper intent execution. The browser and any future model client submit typed requests to the gateway; they do not hold paper positions, idempotency records, kill state, or execution authority.

## Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/agent/status` | Returns paper state, kill state, and the server capability list. |
| `POST` | `/api/v1/paper/intent` | Accepts typed market/risk facts, computes the Rust risk result, and creates an idempotent paper fill only when approved. |
| `POST` | `/api/v1/paper/kill` | Activates the paper kill plane with an operator identity and reason. |
| `GET` | `/api/v1/market/prices` | Proxies public True Markets market data. |
| `POST` | `/api/v1/trade/execute` | Always returns `EXECUTION_DISABLED`; it is not connected to a venue. |

The paper intent endpoint validates supported instruments, finite prices, target and notional limits, freshness, data quality, component disagreement, working-order count, a non-empty deadline, and idempotency key. The caller cannot provide an `approved` status; Rust computes that result from the typed facts. Repeating an idempotency key returns the original server-owned result. A submitted current position must match the server-owned paper position after the first fill. Kill activation blocks subsequent paper intents.

The gateway persists paper positions, idempotency results, kill state, sequence number, and recovery status to `AEGISFLUX_PAPER_STATE_PATH` (default `data/runtime/paper-state.json`). It acquires a create-exclusive sibling lock for its entire process lifetime, so a second gateway refuses to start while the first owns the state. State writes use a temporary file followed by an atomic rename. Missing state starts as `fresh`; valid state starts as `recovered`; corrupt state refuses startup. Cross-host distributed locking and a real venue adapter remain later gates.
