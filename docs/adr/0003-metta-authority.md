# ADR 0003: MeTTa is a bounded policy kernel

## Status

Accepted for the paper-first implementation.

## Review findings

The original `metta/risk_reasoner.metta` was a permissive prototype. It evaluated only a volatility and liquidity expression, did not encode environment permissions, kill-plane state, data freshness, target limits, notional limits, policy versioning, or explicit fail-closed behavior, and used fixture assumptions in its explanation text. It therefore could not serve as an execution-grade approval boundary.

No MeTTa or Hyperon runtime is installed in the current build environment. The repository must not imply that a text file was executed merely because it is syntactically plausible. Until a pinned runtime is installed and parity-tested, `phase1/risk.py` is an explicit reference evaluator for paper testing only.

## Decision

MeTTa receives a finite typed fact set from the host and returns a bounded symbolic result. It cannot fetch market data, access secrets, call a venue, mutate policy, or restart a stopped system. The effective paper decision is the intersection of deterministic numerical checks, the versioned MeTTa policy, market-data quality, environment authorization, and kill-plane state.

The default on missing or malformed facts, unavailable runtime, policy mismatch, stale data, quarantined data, active kill state, or non-paper environment is `blocked`. Every decision records the policy version, source commit, input facts, result, reason codes, and explanation. A future runtime integration requires a pinned version, resource limits, syntax/load tests, decision-parity tests against the reference evaluator, and failure-injection tests proving that runtime errors cannot become approvals.
