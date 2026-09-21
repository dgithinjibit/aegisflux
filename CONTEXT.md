# AegisFlux domain context

## AegisFlux

AegisFlux is the bounded decision and paper-execution platform for explainable quantitative portfolio actions. It is not an order venue and does not treat natural-language output as authorization.

## Signal proposal

A signal proposal is a model-produced research hypothesis with a target, evidence, data snapshot, model version, and uncertainty. It is not an execution intent and cannot submit an order.

## Risk decision

A risk decision is the deterministic, versioned result of evaluating typed facts and policy constraints. Its only result states are `approved`, `reduced`, and `blocked`. The agent can explain it but cannot change it.

## Execution intent

An execution intent is a bounded request to move from a current position toward an approved target under an order type, price collar, slippage limit, participation limit, deadline, and idempotency key. It exists only after risk approval.

## Unknown outcome

An unknown outcome means the system cannot prove whether a submission or lifecycle transition occurred. Unknown is not success and not safe to retry blindly; the affected scope remains blocked until reconciliation.

## Kill plane

The kill plane is an independently authorized control that blocks submissions and may require cancel-all or flatten behavior. Restarting a strategy does not clear a kill state.

## _Avoid_

- “Order” for a signal proposal or risk decision.
- “Approval” for a model response.
- “Retry” when the prior lifecycle outcome is unknown.
- “Live” for public market-data access or paper simulation.
- “Service” or “component” when a precise module or adapter name is available.

## Test seams

The agreed public seams are: public market-data normalization; replay proposal output; typed risk evaluation; coordinator decision output; paper execution submission and recovery; append-only ledger records; reconciliation comparison; kill-plane submission permission; browser/mobile rendered behavior. Tests must observe these interfaces rather than internal helper calls.
