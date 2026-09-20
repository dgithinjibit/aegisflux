# Phase 2 decision coordinator

Phase 2 connects a validated signal proposal to typed risk evaluation without granting the agent venue authority. `packages/omegaclaw/coordinator.py` creates a bounded paper run, validates the signal contract, injects the signal target into a typed risk context, and records the resulting risk decision. It has no venue client and no secret access.

`packages/risk/engine.py` hashes the versioned MeTTa policy source, validates required facts and units, evaluates the deterministic reference policy, and emits `approved`, `reduced`, or `blocked` records. Each record contains the proposed target, approved target, limit snapshot, policy hash, facts, reason codes, proof metadata, expiry, and an integrity hash.

`EvidenceLog` appends hash-chained JSONL events. It exposes no update or delete operation. A later audit service will add retention, access control, durable storage, and replay queries; this local implementation establishes the evidence contract and failure behavior.

Run the Phase 2 tests with:

```bash
python3 -m unittest packages.test_phase2 -v
```

Run the real captured replay through the coordinator and write hash-chained evidence:

```bash
python3 -m phase1.cli coordinate \
  --input data/replay/btc-1d-5m.jsonl \
  --evidence /tmp/omegaclaw-phase2-evidence.jsonl \
  --source-commit "$(git rev-parse --short HEAD)"
```

This creates a bounded paper run and a risk decision. It does not create an execution intent or contact a venue.

The current MeTTa runtime boundary remains explicit. The environment has no pinned MeTTa runtime, so the reference Python engine is the only executable evaluator. A runtime integration is blocked until parity, resource limits, syntax/load validation, and runtime-failure tests are added.
