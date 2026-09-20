# ADR 0002: Event time, availability time, and replay

## Status

Accepted for the paper-first OmegaClaw architecture.

## Decision

Every market event carries both `event_time` and `available_at`. A feature is eligible for a decision only when its availability time is no later than the decision timestamp. Historical correction, reconnect, duplicate, and sequence-gap events are retained as evidence rather than silently rewriting the original input.

Research and paper execution use deterministic replay from immutable snapshot identifiers. A replay must use the same source commit, schema version, feature version, policy version, and data snapshot to reproduce the same signal and risk decision. A correction creates a new linked event; it does not mutate a previous decision record.

## Consequences

This prevents look-ahead leakage and makes a blocked or approved decision explainable after restart. It also means delayed or missing data must quarantine or block a decision rather than being treated as zero or backfilled from hindsight.
