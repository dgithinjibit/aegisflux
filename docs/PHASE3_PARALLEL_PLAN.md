# AegisFlux Phase 3 parallel plan

## Completed vertical slice

The repository now has typed `ExecutionIntent`, deterministic paper execution with fee/spread/slippage/collar/partial-fill/reject/disconnect behavior, stable idempotency keys, append-only ledger records, reconciliation classification, and an independent kill plane. The paper route remains separate from True Markets execution.

## Parallel workstreams

| Workstream | Owned paths | Public seam | Dependencies | Exit evidence |
| --- | --- | --- | --- | --- |
| Paper lifecycle | `packages/execution/` | `PaperExecutionVenue.submit` and `recover` | Risk decision and execution intent | Duplicate retry, partial fill, collar breach, reject, disconnect tests |
| Ledger and audit | `packages/ledger/`, `packages/risk/engine.py` | Append-only event read/replay | Execution result contract | Stable client IDs, hash chain, replayed position |
| Reconciliation | `packages/reconciliation/`, `runbooks/reconciliation.md` | `compare` | Ledger and lifecycle result | Unknown and mismatch scopes remain blocked |
| Kill plane | `packages/kill_plane/`, `runbooks/kill-plane.md` | `can_submit`, cancel-flatten state | None; must remain independent | Strategy, venue, global, cancel-all tests |
| Quant baseline | `phase1/quant_baseline.py`, `phase1/replay.py` | Replay proposal output | Market-event contract | Leakage, walk-forward, disagreement, and quarantine tests |
| Mobile DApp | `frontend/`, Capacitor shell | Read-only gateway and paper portfolio | API contracts; no secrets | Mobile viewport, offline, deep-link, secure-storage tests |
| Skills compliance | `docs/`, `CONTEXT.md`, CI | Repository review | All workstreams | TDD seams agreed, one vertical slice per ticket, review checklist |

## Dependency order

1. Contract tests and typed execution intent.
2. Paper lifecycle and ledger vertical slice.
3. Reconciliation and kill-plane failure paths.
4. Quant walk-forward and leakage validation.
5. Mobile read-only/paper integration.
6. Browser and mobile regression.
7. Testnet adapter only after every unknown outcome and kill-plane test passes.

The `dgithinjibit/skills` review requires pre-agreed public seams, red-green slices, tests at interfaces rather than internal implementation, strict module interfaces, explicit domain vocabulary, and a separate review pass. Parallel work uses separate path ownership; integration is sequential at the contract and full-suite gates.
