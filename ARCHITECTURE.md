# AegisFlux Architecture

## Product identity

AegisFlux is an autonomous quant decision agent built around a deterministic trading-control platform. It is not a chat interface that invents orders, and it is not an unrestricted model with venue credentials. Its job is to coordinate bounded decision cycles, consume versioned quantitative signals, explain decisions, and request execution only after independent risk approval.

## Authority boundaries

| Component | Owns | Cannot do |
| --- | --- | --- |
| AegisFlux agent | Run coordination, user interaction, explanations, bounded research | Read secrets, submit venue orders, edit risk rules, override blocks, restart after a kill |
| Quant service | Point-in-time features, model versions, signal proposals, experiment ledger | Approve risk, construct venue orders, access credentials |
| Market-data service | Raw capture, normalization, freshness, sequence and quality status | Silently rewrite history or mark stale data tradable |
| Risk service | Ledger snapshot, hard limits, exposure calculations, approved/reduced/blocked result | Depend on natural-language output or submit orders |
| MeTTa policy kernel | Typed symbolic facts, policy evaluation, reason codes, proof/explanation | Network access, credentials, venue calls, malformed-fact coercion |
| Execution service | Approved delta, idempotency, pacing, order lifecycle, fills | Increase approved exposure or approve its own risk |
| Reconciliation service | Immutable order/fill/position/balance state and mismatch handling | Hide unknown outcomes or declare unverified state reconciled |
| Kill plane | Strategy stop, venue stop, global block, cancel-all and bounded reduction modes | Depend on the strategy process or auto-resume after a stop |

The control boundary is **desired exposure -> risk-approved exposure -> venue order**. A signal is never an order. An AegisFlux response is never a risk approval. Execution can only trade the delta from an unexpired approved decision.

## Environments

AegisFlux uses isolated configuration, storage, credentials, and network policy for `research`, `paper`, `testnet`, and `live`. The current repository implements research and paper capabilities only. Testnet remains blocked until the True Markets contract is verified. There is intentionally no live endpoint or live credential configuration in this phase.

Any missing or contradictory environment, endpoint, credential scope, policy version, or kill-plane dependency fails closed to paper or blocked state.

## Decision lifecycle

`REQUESTED -> DATA_CHECKED -> SIGNAL_EMITTED -> RISK_EVALUATED -> APPROVED|REDUCED|BLOCKED -> EXECUTION_PLANNED -> SUBMITTED|ACKNOWLEDGED|PARTIAL|FILLED|CANCELLED|REJECTED -> RECONCILIATION_PENDING -> RECONCILED|MISMATCH -> CLOSED|ABORTED`

Every transition is durable, versioned, and replayable. Unknown venue outcomes remain unknown until reconciliation. A restart never infers a fill or rejection.

## Quant authority

The initial quant stack is deliberately small and transparent: lagged momentum/trend, volume/liquidity, and volatility/spread/depth eligibility. Components are pre-registered, cost-aware, evaluated with walk-forward splits, and capped when they disagree. Learned meta-models, reinforcement learning, adaptive routing, and unconstrained model-generated orders are out of scope until independent evidence justifies them.

## MeTTa authority

MeTTa runs inside the pre-trade risk boundary on a finite typed fact set. It may compose policy and produce a proof/explanation object. It may not fetch data, call a venue, access secrets, or turn malformed or missing facts into approval. Numerical limits remain deterministic code and the effective result is the intersection of hard checks, MeTTa policy, venue constraints, and kill-plane state.

## Current release posture

The current codebase has completed the first paper-first data milestone: public True Markets REST history ingestion, decimal-safe normalization, deterministic replay, a transparent quant baseline, a local paper venue, and fail-closed risk reference evaluation. It is **not production trading-ready**. The next implementation phases are: AegisFlux decision coordination; pinned MeTTa runtime parity; paper execution and reconciliation hardening; independent kill plane; then a documented True Markets testnet adapter. Live capability requires a separate evidence and approval package and is disabled by default.

See [the detailed roadmap](docs/AEGISFLUX_ROADMAP.md) for exact file changes and exit criteria.
