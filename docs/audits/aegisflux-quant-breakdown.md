# AegisFlux Quant Baseline Audit and Parallel Work Breakdown

**Audit ID:** `aegisflux-quant-2026-09-21`

**Scope:** `/home/ubuntu/aegisflux/phase1` and `/home/ubuntu/aegisflux/services`, with adjacent schemas and the AegisFlux coordinator inspected where they define the integration boundary.

**Audit snapshot:** repository `HEAD` is `b015743c8846bbca3816b40154adcb448514d9b2`; the worktree was already modified before this audit. No source file was changed by this audit. Existing tests passed: eight phase1 tests and one services test.

## Executive finding

The current implementation is a **deterministic, transparent, paper-oriented signal harness**, not a validated predictive model. It computes a price-only momentum score and a volatility-eligibility score, combines them into a desired target, and emits a structured proposal. It has no outcome label, no point-in-time feature eligibility check, no walk-forward evaluation, no calibration artifact, and no evidence that the signal has predictive value. The improvement plan below therefore treats predictive performance as an **unresolved research question**. A completed slice may establish reproducibility, data integrity, calibration diagnostics, or safer gating; it must not be described as proving alpha, profitability, or future returns.

The most urgent correctness issue is temporal. `phase1/quant_baseline.py:54-98` materializes all points and sets `decision_time` to the latest `event_time`, while `phase1/replay.py:14-21` checks only event-time ordering. Neither path requires `available_at <= decision_time`. In the 289-record fixture `data/replay/btc-1d-5m.jsonl`, all records have `available_at = 2026-09-20T17:36:48Z`, while the current proposal uses `decision_time = 2026-09-20T17:35:00Z`. The current replay therefore uses observations recorded after the declared decision time. This is a structural leakage risk, not evidence of predictive performance.

The second urgent issue is contract drift. The Python baseline serializes Decimal-derived targets, scores, weights, and disagreement as strings, but `schemas/signal-proposal.schema.json:7-22` declares those fields as JSON numbers. `services/quant_adapter.py:8-25` emits a separate `QuantSignal` shape with wall-clock `generated_at`, no snapshot, feature version, decision time, horizon, status, missing-data state, or disagreement. It cannot be treated as a drop-in implementation of the phase1 proposal contract. The Rust gateway also exposes a separate hard-coded response shape; its `metta_approved` field is not a substitute for the typed risk decision and must not be treated as approval authority.

The current paper boundary is a useful starting point. The baseline hardcodes `environment="paper"`; `phase1/risk.py:57-89` fails closed for non-paper environments, stale or non-accepted data, active kill state, target and notional limits, and disagreement limits; and `packages/aegisflux/coordinator.py:39-72` rejects non-paper runs and accepts only `proposed` signals. The boundary is incomplete because the CLI supplies `data_fresh=True` and `current_position="0"` rather than deriving them from replay state, and the coordinator does not yet require point-in-time feature evidence, calibration status, or a walk-forward artifact. These gaps belong in the paper-only gating slice below.

## Current baseline, by seam

| Seam | Current behavior | Audit consequence |
| --- | --- | --- |
| Data model | `MarketPoint` carries `event_time` and `available_at`; normalization quarantines invalid, duplicate, or non-increasing source points. | The raw fields needed for point-in-time research exist, but replay and feature generation do not enforce their relationship. |
| Feature computation | `quant_baseline.generate` uses only price history, the last `max(momentum_window + 1, minimum_points)` points, fixed weights `0.7/0.3`, and a volatility eligibility score. | This is explainable and low-dimensional, but it is not a feature library with contracts, fit artifacts, labels, or liquidity/order-book evidence. |
| Decision timing | The latest event time becomes the decision time. | The declared decision can precede `available_at`; same-bar or post-capture information can be used. |
| Replay | `replay` enforces chronological order only; `fixture_from_history` stores JSONL and a digest; `generate` produces one proposal per symbol from the full materialized input. | This is deterministic snapshot replay, not rolling-origin or expanding-window out-of-sample replay. |
| Outcome semantics | `expected_horizon="next-window"`; `expected_edge_bps=None`; no label is generated or stored. | There is nothing to calibrate and no defined target against which predictive performance could be measured. |
| Disagreement | `abs(momentum - volatility_score) / 2`; component weights are not used in the disagreement calculation. | The value is bounded and deterministic but is not a general ensemble-dispersion measure. |
| Serialization | `asdict` leaves Decimal-derived values as strings; the published signal schema expects numbers. | Consumers can disagree on types, and schema validation cannot be the single contract until this is resolved. |
| Services adapter | Mock signals are fixture values with a fresh `datetime.now`; live mode raises because no licensed client is configured. | The adapter is safely non-live by default, but its output is not replayable or phase1-contract compatible. |
| Paper simulation | `cmd_simulate` evaluates each proposal against `current_position="0"` and the latest price, then submits immediate fills to `PaperVenue`. | It is a local fill harness, not a sequence-aware walk-forward execution simulation with state, latency, partial fills, or cost sensitivity. |
| Gating | Coordinator and risk evaluator are paper-only; execution endpoint remains disabled. | The control direction is correct. Evidence, freshness, state, and research-status gates must be made mandatory rather than caller-supplied defaults. |

## Exact parallel work breakdown

The six slices can proceed in parallel after the **contract decisions** in Slice FC are reviewed. Each slice has an isolated primary ownership area to reduce merge collisions. Integration into `phase1/cli.py`, `phase1/risk.py`, and `packages/aegisflux/coordinator.py` is reserved for Slice PG, even when another slice defines a value that PG later consumes.

### Slice FC — Feature contracts and canonical proposal mapping

**Primary ownership:** `schemas/`, `phase1/market_data.py`, and `services/quant_adapter.py`.

**Objective:** Make event-time, availability-time, feature, and signal representations explicit and machine-validated. Preserve Decimal-safe arithmetic instead of silently converting values through binary floating point.

**Current seam:** `MarketPoint` has the required raw timestamps, but the feature layer has no `FeatureRecord` or `FeatureSet`. The signal schema requires JSON numbers while the Python output contains strings. The services adapter returns a different object with no snapshot or research provenance.

**Required design:**

1. Define a canonical feature record containing `instrument`, `venue`, `decision_time`, `event_time_max`, `available_at_max`, feature values, source event IDs, source snapshot ID, `feature_version`, quality, and an explicit missing-data reason. Reject a record when any source `available_at` is later than its decision time.
2. Define the forecast contract before calibration work begins. At minimum it must contain a signed score, an explicitly declared horizon in bars or duration, a label-definition version, and a research status. A score is not a probability, and a desired target is not an expected return.
3. Resolve the numeric wire type once. The recommended contract is decimal strings for prices, targets, component scores, weights, and disagreement because the phase1 calculations and risk context are Decimal/string based. Amend the schema and validators accordingly, or deliberately canonicalize to JSON numbers at the boundary; do not accept an unbounded `number|string` union.
4. Map the services adapter into the canonical proposal only when supplied an explicit `as_of` time, snapshot ID, model version, feature version, horizon, and status. `datetime.now()` must not influence a replay decision. Keep the live branch fail-closed when no licensed client is configured.
5. Keep rationale display-only. Approval must depend on typed fields and a risk decision, not on text or a service-specific `metta_approved` boolean.

**Deliverables:** versioned feature and signal schemas; a strict adapter mapper; schema-validation tests; a documented decimal serialization decision; a compatibility fixture shared by phase1 and services.

**Acceptance criteria:** a valid proposal round-trips through schema validation; strings/numbers are rejected according to the selected canonical type; missing availability, snapshot, version, horizon, or status is rejected; the services mock can produce a proposal at a supplied fixed time; no proposal carries an implicit live or testnet execution authority.

**Dependencies:** none for scaffolding; Slice PG consumes the final status and provenance fields. Slice CA consumes the forecast and label fields.

### Slice WR — Walk-forward replay and stateful paper evaluation

**Primary ownership:** `phase1/replay.py` and a new `phase1/walk_forward.py`; do not alter risk integration in this slice.

**Objective:** Turn deterministic snapshot replay into a deployment-clock replay that produces per-decision, out-of-sample artifacts without claiming that the baseline predicts returns.

**Required design:**

1. Freeze a replay configuration containing decision cadence, feature lookback, forecast horizon, minimum training history, rolling versus expanding window, validation span, final chronological test span, purge length, embargo length, fee schedule, and fill timing.
2. At each decision time, use only records satisfying `available_at <= decision_time`. Build features from the prefix available at that time. If no eligible prefix satisfies the contract, emit a quarantined artifact rather than fill with hindsight or zero.
3. Produce one fold/decision artifact per instrument and decision time, including train/validation/test ranges, source snapshot ID, source commit, schema version, feature version, model version, and the exact eligible event IDs.
4. Evaluate the current fixed-weight baseline as a pre-registered comparator first. Do not call fixed weights “trained”; do not tune weights or thresholds on the final test period.
5. Generate labels only after the declared horizon has elapsed, and keep labels separate from features. A paper fill must use the first declared executable timestamp after the signal, not the signal bar's close by default.
6. Carry paper position and cash state forward between decisions. Record fees, turnover, exposure, drawdown, unfilled or delayed assumptions, and cost components. A single immediate fill at the latest price is not sufficient for the walk-forward artifact.

**Deliverables:** walk-forward runner; immutable fold manifest; per-fold signal/label/evaluation records; deterministic replay digest that includes configuration and schema versions; a descriptive report with no return or alpha claim.

**Acceptance criteria:** rerunning the same snapshot/config produces byte-identical artifacts; adding data after a decision cannot alter that decision; every evaluated decision has a declared availability and horizon; final-test labels are not available to fitting or threshold selection; metrics are reported per fold and aggregate only as observed diagnostics, with costs and sample counts.

**Dependencies:** Slice FC contract freeze for timestamps and forecast semantics. Slice LT supplies adversarial fixtures. Slice PG consumes the resulting research-status and fold evidence.

### Slice LT — Leakage and hindsight test suite

**Primary ownership:** new tests under `phase1/` and `services/`, plus synthetic fixtures under a dedicated test-fixture path. No production integration edits.

**Objective:** Make temporal leakage a failing test rather than a review assumption.

**Required tests:**

1. **Availability gate:** an event with `available_at > decision_time` is excluded or quarantined; it cannot change the signal.
2. **Delayed correction:** an event with an in-range event time but later correction availability is excluded from the earlier decision and retained as evidence.
3. **Future append invariance:** append a large future price shock and assert that all earlier feature values, scores, targets, disagreement, and decision IDs remain unchanged.
4. **Label overlap:** a training label interval overlapping a validation/test interval is removed; the embargo is at least the declared maximum horizon plus publication latency.
5. **Fold-local preprocessing:** changing future-period values does not change a scaler, rank, winsorization bound, or imputation artifact fitted for an earlier fold.
6. **Ordering and duplicate handling:** equal timestamps, out-of-order points, duplicate event IDs, and duplicate `(event_time, price)` records are rejected or quarantined according to the contract; they are never silently sorted into a new history.
7. **Execution hindsight:** a later bar crossing a price cannot create a fill before the declared executable timestamp; partial-fill and no-fill cases remain explicit.
8. **Service determinism:** the mock adapter produces identical output for the same supplied `as_of`, snapshot, and symbols; wall-clock time is not a decision input.
9. **Schema mismatch:** current string/number drift is caught by validation rather than accepted by implicit coercion.
10. **Universe hindsight:** a synthetic symbol that becomes available only later cannot appear in an earlier decision universe.

**Deliverables:** deterministic unit tests, property-style invariants for append and availability behavior, and a leakage-test report that identifies the exact reason code for every blocked case.

**Acceptance criteria:** all ten classes have a positive and negative case; a deliberately injected future-data bug fails the suite; tests run without network access or credentials; failure output identifies decision time, availability time, snapshot, and offending event ID.

**Dependencies:** can begin immediately with synthetic records; final assertions consume Slice FC and WR contracts.

### Slice CA — Calibration diagnostics

**Primary ownership:** new `phase1/calibration.py` and calibration fixtures; no direct risk-policy changes.

**Objective:** Add calibration as a research diagnostic only. Do not convert a score into a claim of probability or predictive performance without a defined label and out-of-sample protocol.

**Required design:**

1. Select and version one forecast meaning. The safest first choice is a direction-event probability `p_up` over a declared horizon. Keep the current signed score separate. Do not infer `expected_edge_bps` from `p_up`; leave it null until a separately defined return label and cost model exist.
2. Fit a calibrator only within each training/validation origin. Use one pre-registered method, such as Platt scaling or isotonic regression, and do not select the method after inspecting the final test.
3. Apply the frozen calibrator to the next untouched fold. Store calibrator version, fit snapshot, fit interval, horizon, sample count, and status (`unverified`, `insufficient_data`, or `oos_diagnostic`).
4. Report reliability bins, Brier score, log loss, calibration slope/intercept where sample sizes permit, and confidence intervals or sample counts. These are descriptive diagnostics, not evidence of profitable trading.
5. If labels are unavailable, emit `insufficient_data` and keep the proposal eligible only for research review. Calibration must never increase a desired target or bypass disagreement/risk gates.

**Deliverables:** versioned calibration artifact; fold-local calibration runner; reliability and score report; tests for insufficient samples, constant labels, deterministic fitting, and test-label isolation.

**Acceptance criteria:** no calibrator reads final-test outcomes before the final report; same fit input yields the same artifact; the output clearly distinguishes raw score, calibrated probability, and desired target; `expected_edge_bps` remains null unless its label and cost contract are separately approved; no calibration status enables a non-paper environment.

**Dependencies:** Slice FC forecast/label contract and Slice WR fold manifests. Slice LT verifies test-label isolation. Slice PG consumes only the status, never a calibration metric as an approval by itself.

### Slice DG — Component disagreement and ensemble evidence

**Primary ownership:** new `phase1/disagreement.py` and disagreement contract tests; Slice PG owns later risk-policy wiring.

**Objective:** Replace the current unweighted two-component difference with a general, explainable dispersion measure and preserve component evidence.

**Required design:**

1. Require component scores in `[-1, 1]`, non-negative weights, and weights summing to one within an explicit Decimal tolerance. Missing or invalid components produce quarantine/invalid status, not a silently reweighted ensemble.
2. Compute the ensemble score `s_bar = sum(w_i * s_i)` and weighted mean absolute disagreement `D = sum(w_i * abs(s_i - s_bar)) / 2`. The division keeps the metric in `[0, 1]` for scores in `[-1, 1]`; record `disagreement_method="weighted_mad_v1"`.
3. Preserve every component score, direction, weight, feature provenance, and missing-data reason. Do not hide disagreement through a meta-model.
4. Version thresholds as configuration. Start with safety defaults of **reduce above `0.25` and block above `0.50`**, subject to review as policy defaults rather than tuned performance parameters. A disagreement threshold is a risk control, not an alpha selector.
5. If all components agree but calibration is unverified, disagreement remains low and calibration remains unverified. The two statuses must not be conflated.

**Deliverables:** pure disagreement function; schema field for method/version; threshold configuration; component-level evidence; tests for equal components, weight changes, missing components, out-of-range scores, and threshold boundaries.

**Acceptance criteria:** equal component scores yield zero; changing weights changes `s_bar` and `D` according to the declared formula; `D` is deterministic and bounded; the risk layer receives only the typed value and policy version; no disagreement result is presented as predictive confidence.

**Dependencies:** Slice FC component contract. Slice CA may add calibrated component probabilities later, but disagreement must work independently of calibration. Slice PG wires the decision outcomes.

### Slice PG — Paper-only gating and evidence authority

**Primary ownership:** `phase1/cli.py`, `phase1/risk.py`, `packages/aegisflux/coordinator.py`, and the paper-harness integration tests.

**Objective:** Ensure that research artifacts, uncalibrated outputs, or incomplete replay evidence cannot become an execution authority. Preserve the existing paper-only boundary and make every gate fail closed.

**Required design:**

1. Keep `environment="paper"` mandatory for the coordinator and paper venue. Any `research`, `testnet`, or `live` proposal is rejected before risk evaluation or venue submission. There is no fallback from a failed gate to a weaker environment.
2. Require `status="proposed"`, accepted data quality, `data_snapshot_id`, source commit, schema/feature/model versions, decision time, availability evidence, fold ID or explicit fixed-baseline comparator ID, forecast horizon, and disagreement method/version before risk evaluation. `quarantined`, `invalid`, `insufficient_data`, or missing evidence blocks.
3. Compute `data_fresh` from the replay clock and the declared freshness limit. Do not pass `True` from the CLI. Derive current position from the stateful paper ledger/replay, not a hard-coded zero for every proposal.
4. Require the risk decision to be `approved` or `reduced` before a paper fill. Preserve reason codes and append-only evidence. A calibration metric, rationale string, service boolean, or natural-language response cannot approve a target.
5. Keep the external execution endpoint disabled. The services adapter may produce research/proposal data but must not submit orders, read credentials, or turn `WORLDQUANT_MODE=live` into a network path without a separately approved licensed client and environment gate.
6. Add a negative environment matrix: research cannot submit to paper venue; testnet/live are always blocked in this phase; missing MeTTa runtime blocks when strict runtime mode is requested; active kill, stale data, quarantined data, excessive disagreement, and malformed facts all block.
7. Record the complete evidence tuple: run/request/decision IDs, source commit, snapshot, schema/config/policy versions, feature/model/calibration/disagreement versions, eligible event IDs, risk facts, decision reason codes, and paper fill IDs.

**Deliverables:** fail-closed gate changes; environment matrix tests; evidence completeness validator; no-network/no-credential integration tests; stateful paper replay wiring.

**Acceptance criteria:** no test or code path can create a non-paper venue action; a proposal with future availability, missing evidence, unverified research status, stale data, or excessive disagreement is blocked; repeated paper replay is deterministic and idempotent; the disabled API still returns `EXECUTION_DISABLED`; strict MeTTa parity remains a separate gate and is not claimed by the Python reference evaluator.

**Dependencies:** consumes FC, WR, LT, CA, and DG artifacts. This is the final integration lane, but its negative tests can be written in parallel against current behavior.

## Parallel sequencing and merge rule

**Wave 0 — contract review:** approve the canonical decimal representation, forecast meaning, horizon, label definition, status vocabulary, and availability rule in FC. No performance threshold may be selected from an outcome series in this wave.

**Wave 1 — parallel lanes:** WR builds the walk-forward manifest; LT builds adversarial fixtures; CA builds fold-local calibration diagnostics; DG builds the pure disagreement function; PG builds environment and evidence negative tests; FC completes schema and services mapping. These lanes should not edit one another's primary ownership files.

**Wave 2 — integration:** PG connects the versioned artifacts to the coordinator, risk evaluator, CLI, and paper ledger. LT runs against the integrated path. The final test period is frozen before any descriptive results are reviewed.

**Wave 3 — paper observation only:** run the frozen artifact in local replay and then shadow/paper mode. Observation can reveal data or operations defects. It is not permission to retune repeatedly or to claim predictive performance.

## Test seams that must remain visible

| ID | Test seam | Expected invariant |
| --- | --- | --- |
| TS-01 | `market_data.normalize_history_payload` to FeatureRecord | Source timestamps, availability, IDs, and snapshot identity survive normalization without silent repair. |
| TS-02 | `replay.replay` to walk-forward clock | Event order, decision clock, availability filter, purge, and embargo are explicit and deterministic. |
| TS-03 | `quant_baseline.generate` to canonical signal schema | Decimal representation, UUID, status, horizon, component evidence, and snapshot fields validate exactly. |
| TS-04 | `services.quant_adapter.demo_signals` to mapper | Fixed `as_of` and snapshot produce repeatable canonical proposals; `generated_at` cannot affect a decision. |
| TS-05 | Future append mutation | Any future-only mutation leaves earlier outputs byte-identical. |
| TS-06 | Delayed availability/correction | Event-time presence alone is insufficient; availability after decision causes quarantine/exclusion. |
| TS-07 | Fold-local transform fit | Future-period values cannot alter earlier fold preprocessing artifacts. |
| TS-08 | Label purge and embargo | No training label interval overlaps validation/test information. |
| TS-09 | Fill timing and paper ledger | Target delta uses carried-forward position and the first declared executable point; costs and no-fill states are explicit. |
| TS-10 | Calibration isolation | Calibrator fit does not read final-test labels; insufficient data remains an explicit non-approval status. |
| TS-11 | Disagreement formula | Component scores and weights yield the declared weighted-MAD value and boundary decisions. |
| TS-12 | Coordinator/risk environment matrix | Only accepted `paper` proposals can reach `PaperVenue`; research, testnet, live, quarantine, stale, and missing-evidence cases fail closed. |
| TS-13 | Evidence log | Source commit, snapshot, versions, facts, reason codes, and paper fill IDs are reproducible and tamper-evident. |
| TS-14 | Network and credential boundary | Quant research and services tests run offline and cannot invoke a venue or require credentials. |

## Gaps and explicit non-claims

The current fixture is a single captured BTC spot history with 289 records. It does not establish a representative universe, venue liquidity, order-book depth, fill behavior, or current market conditions. The current baseline has no label, so it cannot support a calibration result. The current mock services values are demonstration fixtures, not live factor-feed evidence. The existing deterministic tests establish implementation behavior only; they do not establish predictive performance.

This plan does not promise a positive return, a profitable strategy, a calibrated forecast, live readiness, testnet readiness, or regulatory approval. It does not authorize credentials, venue orders, custody, or customer funds. A “pass” in any slice means that the stated software and evidence invariant holds. It does not mean that the signal predicts future prices.

## References

[1]: https://github.com/dgithinjibit/aegisflux "AegisFlux repository"

[2]: https://github.com/dgithinjibit/aegisflux/blob/main/phase1/quant_baseline.py "AegisFlux phase1 quant baseline"

[3]: https://github.com/dgithinjibit/aegisflux/blob/main/phase1/replay.py "AegisFlux phase1 replay primitives"

[4]: https://github.com/dgithinjibit/aegisflux/blob/main/phase1/market_data.py "AegisFlux phase1 market-data normalization"

[5]: https://github.com/dgithinjibit/aegisflux/blob/main/services/quant_adapter.py "AegisFlux services quant adapter"

[6]: https://github.com/dgithinjibit/aegisflux/blob/main/schemas/signal-proposal.schema.json "AegisFlux signal proposal schema"

[7]: https://github.com/dgithinjibit/aegisflux/blob/main/docs/adr/0002-time-and-replay.md "AegisFlux ADR 0002: event time, availability time, and replay"

[8]: https://github.com/dgithinjibit/aegisflux/blob/main/docs/audits/quant-architecture-research.md "AegisFlux quantitative architecture research audit"

[9]: https://github.com/dgithinjibit/aegisflux/blob/main/packages/aegisflux/coordinator.py "AegisFlux bounded decision coordinator"

[10]: https://github.com/dgithinjibit/aegisflux/blob/main/phase1/risk.py "AegisFlux phase1 reference risk evaluator"

---

**Document status:** source-grounded audit and implementation breakdown. No source changes were made.

**Author:** Manus AI
