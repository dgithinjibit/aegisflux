# Restart runbook

On restart, load the last valid policy hash, decision evidence, append-only ledger, kill-plane snapshot, and unresolved reconciliation scopes. Do not reconstruct fills from UI state or rerun a signal automatically. If any order is unknown, keep the affected scope blocked and run reconciliation before resuming paper submissions. Resume is an explicit bounded run with a new request ID.
