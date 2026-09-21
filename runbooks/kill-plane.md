# Kill-plane runbook

The kill plane is independent of AegisFlux decision coordination and can block new submissions when strategy code is unavailable. `strategy-stop` blocks one strategy, `venue-stop` blocks one venue, `global-stop` blocks all submissions, and `cancel-flatten` additionally requires cancel-all and flatten workflows. Every activation records scope, reason, authorization, and time. A stop is not cleared by restarting the strategy.
