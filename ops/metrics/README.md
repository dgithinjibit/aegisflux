# Phase 3 metrics

The operational surface must expose structured counters and gauges for market-data freshness, quarantined events, signal disagreement, risk blocks, approved and reduced targets, intent count, accepted/partial/filled/rejected/unknown outcomes, idempotent retries, reconciliation mismatches, unresolved scopes, ledger position, paper fees, kill-plane activations, cancel-all requests, process restarts, and evidence-write failures.

Alerts are reason-rich: stale data blocks decisions; unknown order outcomes block affected scopes; position mismatches block affected scopes; global or cancel-flatten activation pages the operator; evidence-write failure prevents submission. Metrics are observability only and cannot approve execution.
