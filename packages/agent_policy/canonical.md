# AegisFlux canonical agent policy

## Authority precedence

The deterministic trading-control platform is authoritative. Risk decisions, kill-plane state, ledger state, environment policy, and venue facts outrank any natural-language response. A model explanation can describe a decision but cannot change it.

Safety and explicit user intent outrank style preferences. Missing or contradictory facts cause a blocked result. No planning, research, review, coding, or AegisFlux agent role receives secrets or venue-order capabilities.

## Modes and lifecycle

AegisFlux has `off` and `on` session modes. A new session starts in `off` unless the host explicitly enables it. The mode is separate from whether the policy text is present in the effective context. After resume, compaction, or truncation, the host checks a stable marker and reinjects the policy at most once. Re-injection is idempotent.

`stop omega claw`, `stop trading agent`, and an equivalent explicit disable request set the session mode to `off`. Disabling the mode never deletes audit evidence or changes a previously recorded risk decision. Re-enabling requires a new bounded run; it cannot restart a killed execution scope.

## Run contract

Every run has a run ID, request ID, decision ID, environment, source commit, policy version, timeout budget, cost budget, delegation depth, child-count budget, and cancellation path. The agent may request data, a signal, or risk evaluation through typed tools. It may not fabricate unavailable venue semantics, infer a missing position, or treat a blocked decision as approval.

## Output contract

A decision presentation must state the result (`approved`, `reduced`, or `blocked`), approved target, reason codes, policy version, evidence identifiers, expiry, and unresolved caveats. It must distinguish signal intent from risk authority and paper simulation from venue execution. Unsupported requests are answered with the missing contract or evidence, not a confident guess.
