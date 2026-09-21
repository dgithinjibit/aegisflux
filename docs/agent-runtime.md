# AegisFlux agent runtime

The AegisFlux runtime is a bounded coordinator, not an unrestricted autonomous trader. It accepts a typed paper `SignalProposal`, invokes the deterministic risk boundary, creates an `ExecutionIntent` only for an approved or reduced decision, submits only to the local paper venue, records lifecycle evidence, and remains subject to the independent kill plane.

The runtime has no capability for secrets, venue orders, risk overrides, custody, wallet signing, or live/testnet execution. Those capabilities are absent from its allowlist rather than hidden behind prompts.

## Production default

`AgentConfig.require_metta_runtime` defaults to `true`. Because this repository does not yet contain a pinned executable MeTTa runtime, the production-mode agent blocks with `METTA_RUNTIME_UNAVAILABLE`. This is intentional. The Python policy implementation is a parity reference and cannot silently become the approval authority.

## Reference-mode replay

For offline development only, the CLI can use the non-production Python reference policy:

```bash
python3 -m phase1.cli agent-run \
  --input data/replay/btc-1d-5m.jsonl \
  --root /tmp/aegisflux-agent-run \
  --reference-risk-engine
```

This path is still paper-only. It does not grant venue access and must not be used as evidence for testnet or live readiness.

## Lifecycle and restart behavior

Each run is bounded by timeout, cost, depth, and child-count budgets. Agent state, decision evidence, execution intent, paper lifecycle, ledger records, reconciliation status, and kill-plane events are persisted under the runtime root. A restart during a `running` cycle restores to `BLOCKED` with `RESTART_DURING_CYCLE`; it never infers a fill, rejection, or safe retry. An unknown paper outcome blocks the runtime until a later recovery implementation produces authoritative evidence.
