# AegisFlux Roadmap

## Decision summary

AegisFlux should be built as an **internal decision agent around a deterministic trading-control platform**, not as an unrestricted autonomous trader. The agent may consume quant signals, request explanations, compare scenarios, and invoke approved analysis tools. It must not hold exchange credentials, construct arbitrary live orders, bypass the risk service, or restart trading after a stop. Quantitative signals, MeTTa symbolic risk reasoning, order execution, reconciliation, and emergency controls must remain separate components with typed interfaces.

The audited `dgithinjibit/skills` repository is suitable as a supplemental engineering workflow dependency. It is not a trading-control framework and provides no evidence of market-data validation, pre-trade limits, order authorization, reconciliation, kill switches, surveillance, or trading incident response.[1] The audited `dgithinjibit/i-have-adhd` repository is useful as a reference for canonical agent policy, reversible session state, idempotent context injection, thin adapters, and blind evaluation. Its fork provenance and failed checked-in release gate mean it should be adapted rather than copied.[2] The quantitative research supports a small, transparent, cost-aware, paper-first system with an independent risk gate and an independent kill plane.[3]

**Target state for this roadmap:** one venue, one or two liquid instruments, deterministic replay, paper trading, transparent momentum/liquidity/volatility inputs, pre-registered ensemble components, MeTTa-backed risk decisions, full event and decision auditability, and an independent cancel/block plane. A future True Markets adapter is a contract and testnet workstream only. This roadmap does **not** establish production readiness or authorize live capital.

## 1. System boundaries

### 1.1 Components and authority

| Component | Owns | Explicitly cannot do |
|---|---|---|
| **AegisFlux agent** | User interaction, run coordination, explanations, bounded research requests, and presentation of structured decisions | Read secrets; submit exchange orders; edit risk policy at runtime; override a block; restart after a kill; infer missing venue semantics |
| **Quant research and signal service** | Point-in-time features, walk-forward models, signal versions, experiment ledger, and desired exposures | Hold credentials; approve risk; create venue-specific orders; alter the audit log |
| **Market-data service** | Raw event capture, normalization, availability timestamps, data-quality status, and historical snapshots | Rewrite historical inputs silently; declare a signal tradable when freshness or book integrity fails |
| **Portfolio and risk service** | Positions, balances, exposure, limits, risk state, and pre-trade decisions | Increase the approved target; depend on the agent's natural-language answer; submit an order directly to a venue |
| **MeTTa policy kernel** | Symbolic evaluation of typed facts against versioned risk rules, reason codes, and proof or explanation objects | Fetch external data; call a venue; access credentials; silently coerce malformed or missing facts into approval |
| **Execution service** | Order construction from an approved delta, idempotent client IDs, pacing, cancel/replace, acknowledgements, fills, and execution-quality metrics | Exceed the approved target; approve its own risk; retry an ambiguous submission without idempotency and reconciliation |
| **Ledger and reconciliation service** | Immutable order/fill/position/balance state, venue comparison, mismatch detection, and recovery workflow | Hide unresolved mismatches; mark a position reconciled without evidence |
| **Kill plane** | Strategy stop, venue stop, global new-order block, cancel-all, and bounded flattening where separately authorized | Depend on the strategy process or agent; auto-resume after a stop; grant new permissions |
| **True Markets adapter** | A future translation between AegisFlux execution intents and documented True Markets semantics | Define AegisFlux policy; invent unsupported order semantics; be enabled before contract, signing, credential, and failure tests pass |
| **Audit and observability plane** | Append-only decision events, configuration and version evidence, metrics, alerts, and incident reconstruction | Be edited by the strategy or agent; accept mutable explanations that replace recorded facts |

The critical boundary is between **desired exposure**, **risk-approved exposure**, and **venue order**. A signal emits a desired target. The risk service, including MeTTa policy evaluation, emits an approved target or a block. Execution can trade only the delta to that approved target. The adapter can transmit only an execution instruction signed or authorized by the execution service. No natural-language response is an authority boundary.

### 1.2 Reference architecture and data flow

```text
Historical / live market events
          |
          v
Raw event store + normalized event stream
          |
          v
Availability and data-quality gate -----> quarantine / alert / audit event
          |
          v
Point-in-time feature builder
          |
          v
Walk-forward model registry and signal service
          |
          v
Signal: desired exposure + model evidence
          |
          v
AegisFlux decision coordinator
          |
          v
Typed risk context -> MeTTa symbolic policy kernel
          |                         |
          |                         +--> rule facts, proof, reason codes
          v
Risk decision: approved / reduced / blocked
          |
          v
Paper execution service -----------------------> paper venue simulator
          |                                             |
          | future, separately gated -------------------+
          v                                             v
True Markets adapter (testnet first)             acks / fills / rejects
          |                                             |
          +---------------------------> ledger and reconciliation
                                               |
                                               v
Audit log, dashboards, alerts, and kill plane

Independent kill plane: blocks new orders and cancels working orders
without depending on AegisFlux, signal, or execution health.
```

The data layer must retain both **event time** and **availability time**. A feature may be used only when its availability timestamp is no later than the simulated or live decision timestamp. Raw events, normalized events, corrections, reconnects, and quarantined messages must be retained so that a decision can be replayed without silently reconstructing history.[3]

### 1.3 Environment separation

AegisFlux needs separate credentials, configuration, storage, and network policy for four environments:

1. **Research:** offline or read-only data. No order or venue credentials.
2. **Paper:** deterministic simulator and live market-data replay or observation. No venue order credentials. This is the first operational target.
3. **Testnet:** a real adapter against a venue test environment, if True Markets provides one. Testnet credentials must be isolated, rate-limited, and unable to reach a production endpoint.
4. **Live:** not part of the initial implementation. A live environment requires a separate approval package covering venue semantics, authentication and signing, key custody, risk limits, monitoring, reconciliation, incident response, and applicable legal or compliance review.

Configuration must fail closed. If an environment identifier, venue endpoint, credential scope, risk-policy version, or kill-plane connection is missing or contradictory, the process must remain in paper or blocked mode rather than infer a default.

## 2. Data contracts and decision lifecycle

### 2.1 Event identity and versioning

Every meaningful object receives a stable identifier and carries the following envelope:

```yaml
run_id: uuid
request_id: uuid
decision_id: uuid
parent_id: uuid|null
created_at: timestamp
observed_at: timestamp|null
available_at: timestamp|null
environment: research|paper|testnet|live
instrument: string|null
venue: string|null
source_commit: git_sha
config_version: string
schema_version: string
data_snapshot_id: string|null
model_version: string|null
policy_version: string
actor: agent|signal|risk|execution|venue|operator|system
```

The envelope is immutable once written. A correction creates a new event linked to the prior event. A retry reuses the same idempotency key when it represents the same action; it does not silently create a new order intent.

### 2.2 Core messages

**Signal message.** The signal service emits `SignalProposal`, not an order. It contains instrument, decision timestamp, current observed position if available, desired target position or exposure, each component forecast, component weights, missing-data flags, disagreement measure, expected holding horizon, expected edge, and the model, feature, data snapshot, and code versions used.

**Risk context.** The coordinator constructs `RiskContext` from the signal, authoritative ledger state, current working orders, current market and venue health, account limits, regime state, and the kill-plane state. Facts are typed and unit-bearing. A missing price, stale book, unknown position, malformed decimal, or unavailable policy input is a block, not a zero.

**Risk decision.** The risk service emits exactly one of `approved`, `reduced`, or `blocked`. The decision includes the proposed target, approved target, limit snapshot, policy version, MeTTa program hash, evaluated facts, reason codes, proof or explanation object, expiry time, and a decision signature or equivalent integrity marker. `reduced` is not an implicit approval for execution beyond the returned target.

**Execution intent.** The execution service accepts only a non-expired approved decision and produces an `ExecutionIntent` containing the approved delta, allowed order types, price collar, maximum participation, maximum messages, deadline, and idempotency key. It rejects an intent if the ledger, risk state, kill state, or venue state has changed in a way that invalidates the approval.

**Venue report.** A venue adapter reports submission result, venue order ID, client order ID, acknowledgement time, reject reason, cancel result, fill quantity, fill price, fee, funding or other charge, and raw response reference. Unknown submission outcomes remain `unknown` until reconciled; they are never blindly retried.

### 2.3 Decision lifecycle

The lifecycle is explicit and replayable:

1. `REQUESTED`: a scheduled or user-authorized decision cycle receives a run ID and bounded budget.
2. `DATA_CHECKED`: the data gate verifies freshness, clock health, symbol metadata, book validity, and required availability timestamps.
3. `SIGNAL_EMITTED`: the quant service emits a versioned proposal and records component forecasts and disagreement.
4. `RISK_EVALUATED`: the risk service snapshots ledger, orders, limits, venue health, kill state, and policy facts.
5. `APPROVED`, `REDUCED`, or `BLOCKED`: MeTTa and deterministic hard checks return a decision with reason codes. Any engine, fact, or policy failure becomes `BLOCKED`.
6. `EXECUTION_PLANNED`: only an unexpired approved or reduced target is converted into an allowed delta and idempotency key.
7. `SUBMITTED`, `ACKNOWLEDGED`, `PARTIAL`, `FILLED`, `CANCELLED`, or `REJECTED`: the execution service records the order lifecycle without collapsing partial and unknown states.
8. `RECONCILIATION_PENDING`: order, fill, balance, and position records are compared with the paper venue or testnet venue.
9. `RECONCILED` or `MISMATCH`: a mismatch blocks new exposure for the affected scope and creates an incident record.
10. `CLOSED` or `ABORTED`: the decision cycle records its final state, cost, P&L attribution if available, and all unresolved caveats.

A restart, reconnect, or process replacement resumes from durable state. It does not infer that an in-flight order was rejected or filled. The recovery procedure first queries the venue or simulator, reconciles state, and only then permits a new execution intent.

### 2.4 MeTTa policy boundary

MeTTa is the symbolic reasoning layer **inside** the pre-trade risk boundary. It should consume a finite, typed fact set and return a deterministic decision object. It must not be a general-purpose planner with network access. Risk policy is versioned as code and data; every change receives a reviewable diff, tests, and a policy hash.

The initial policy vocabulary should cover:

- environment permission: research, paper, testnet, or live;
- strategy and model authorization;
- instrument, venue, and side authorization;
- maximum order notional and maximum position notional;
- gross, net, leverage, concentration, and liquidation-distance limits where applicable;
- turnover, order rate, and message rate limits;
- stale-data, spread, depth, and venue-health gates;
- daily loss, drawdown, and stress-loss limits;
- duplicate-order and unresolved-reconciliation blocks;
- price collar, tick size, lot size, and minimum order checks;
- kill-plane state and restart cooldown; and
- human approval requirements for any capability that is not paper-only.

Numerical limit enforcement must be deterministic and independently tested. MeTTa may provide the symbolic explanation and rule composition, but a malformed or unavailable MeTTa runtime cannot turn a rejected transaction into an approval. The effective result is the intersection of hard numerical checks, symbolic policy, venue constraints, and kill-plane state.

## 3. Quant stack

### 3.1 Initial signal scope

The first model should be deliberately small:

- a market exposure benchmark;
- a lagged momentum or trend component over a pre-registered set of horizons;
- a volume or liquidity component using only data available at the decision time; and
- volatility, spread, and depth features used first for eligibility and risk scaling rather than as an unconstrained return predictor.

Use two or three pre-registered components with equal weights initially. Cap each component's contribution. If the components materially disagree, reduce exposure or block. Do not add a learned meta-model until each component is independently evaluated out of sample and the aggregate can be explained.

This scope is consistent with the research audit's evidence for market, size, momentum, volume, liquidity, and volatility families, but that evidence is historical and does not establish current profitability.[3] The agent must measure the actual venue and instrument rather than copy published factor definitions.

### 3.2 Validation and research governance

The research clock, forecast horizon, label horizon, and feature availability boundary must be declared before performance is inspected. The validation protocol is rolling-origin or expanding-window walk-forward:

1. Fit scalers, ranks, winsorization bounds, imputation, feature selection, and model parameters on the training slice only.
2. Apply those artifacts forward without refitting on validation or final test data.
3. Purge training observations whose label intervals overlap the validation or test interval, then apply an explicit embargo for the label horizon and publication latency.
4. Keep one chronological final test period untouched by feature, threshold, model, or cost selection.
5. Simulate execution at the first executable timestamp after the signal, not at a hindsight close.
6. Report every fold and aggregate results net of fees, spread, latency, slippage, impact, partial fills, unfilled opportunity cost, funding or borrow, and transfer or settlement costs where applicable.
7. Record every tested feature, horizon, model, universe, threshold, cost assumption, and disposition in a research ledger.

A model is not promotable because a backtest has a target return or Sharpe ratio. Promotion requires reproducibility, leakage tests, cost sensitivity, stable behavior across folds, and an operationally successful paper run.

### 3.3 Regime logic

Use a transparent, lagged volatility and liquidity state machine first. It should have hysteresis and a minimum dwell time to avoid rapid toggling. Its first authority is to lower risk, raise the expected-edge hurdle, slow execution, or block new trades. It should not dynamically select among many fitted alphas. A future hidden Markov or change-point model is research-only until filtered, leakage-free, walk-forward evidence and operational tests justify it.[3]

### 3.4 Execution economics

The simulator and future adapter must expose, rather than hide, the execution-risk parameters. At minimum the model needs maker or taker fees, contemporaneous spread, latency, adverse selection, participation relative to displayed and traded liquidity, partial fills, cancellation risk, impact, funding or borrow, and any transfer or settlement cost. A time-sliced policy is an acceptable later comparison, but multi-venue adaptive routing is explicitly deferred. No trade is eligible when expected edge fails to clear a declared cost buffer plus a risk buffer.

## 4. Audit trail and operations

### 4.1 Append-only evidence

The audit plane must record enough information to reconstruct why a decision existed and what happened after it. Each decision record includes:

- the complete event envelope and parent-child links;
- user or scheduler request and authorization context;
- raw and normalized data snapshot identifiers;
- feature and model versions, component forecasts, and ensemble weights;
- portfolio, working-order, balance, and venue-health snapshots;
- risk limits and policy version;
- MeTTa source hash, compiled artifact hash if applicable, facts, rule results, and explanation;
- approved target, execution intent, idempotency key, and expiry;
- all venue or simulator responses, fills, fees, cancels, and retries;
- reconciliation result and any mismatch or incident ID; and
- code commit, configuration checksum, environment, operator action, and kill-plane events.

The event store should be append-only with access control and tamper-evident chaining or equivalent integrity protection. Corrections are linked events. The system must retain raw venue responses, not only parsed fields, until the retention policy is approved.

### 4.2 Metrics and alerting

The minimum telemetry covers data freshness, packet gaps, duplicate or crossed books, clock drift, parser errors, feature missingness, model drift, forecast disagreement, decision-block rate, exposure, leverage, concentration, turnover, loss, drawdown, order acknowledgements, rejects, cancel latency, fill ratio, realized spread, slippage, impact, message rate, unclosed orders, process heartbeats, queue depth, API errors, deployment version, configuration checksum, and every kill or restart event.[3]

Alerts must include the relevant snapshot IDs, model and policy versions, current positions, active orders, venue, and reason code. Dashboards are not a substitute for durable evidence. An incident can be closed only after the affected decisions, orders, fills, reconciliation state, and restart authorization are recorded.

### 4.3 Independent kill plane

The kill plane implements four scopes:

1. **Strategy stop:** block new orders for one strategy while allowing only separately authorized risk reduction.
2. **Venue stop:** block and cancel orders for a venue or instrument when feed, API, or reconciliation health fails.
3. **Global new-order stop:** block all new orders while preserving observation and recovery functions.
4. **Global cancel/flatten mode:** cancel all or selected working orders and, only under a separately approved policy, submit bounded risk-reduction actions.

Automatic triggers include stale or inconsistent data, lost connectivity, position mismatch, duplicate-order detection, reject or cancel bursts, rate breach, abnormal slippage, price-collar breach, unexpected leverage, loss or drawdown thresholds, and process or clock failure. Restart requires human acknowledgement, data and venue-health confirmation, ledger-to-venue reconciliation, cancellation confirmation, cooldown, and a paper observation or canary test. Process recovery alone never resumes trading.[3]

## 5. Sandbox and testnet gates

### Gate A: deterministic research

Pass criteria are point-in-time data fixtures, synthetic leakage tests, train-only preprocessing tests, deterministic replay, versioned feature and model artifacts, explicit purge and embargo, and a complete research ledger. No credentials or order tools are permitted.

### Gate B: paper decisioning

Pass criteria are stable signal and risk schemas, MeTTa fail-closed behavior, hard-limit tests, stale-data and malformed-fact blocks, decision replay that reproduces the same decision hash, bounded agent delegation, and audit records that contain all required evidence. Paper trading must run without venue order credentials.

### Gate C: paper execution and recovery

Pass criteria are idempotent order submission, duplicate-order detection, partial fill handling, unknown-outcome recovery, cancel and replace behavior, position and balance reconciliation, burst and rate-limit tests, simulated disconnect and restart, kill-plane cancel-all, and no exposure beyond the approved target. A target return is not a gate.

### Gate D: True Markets testnet adapter

This gate is conditional on True Markets providing a documented test environment or another safely isolated venue surface. Before implementation, obtain and pin the adapter contract for authentication and signing, endpoint and environment separation, nonce or timestamp rules, client order IDs, order types, tick and lot rules, post-only and reduce-only behavior, partial fills, cancel-all semantics, websocket and polling recovery, rate limits, rejects, fees, funding, margin and liquidation semantics, and position or balance truth. Unknown semantics are a blocker.

The adapter must first pass contract tests against recorded fixtures and then testnet tests for create, acknowledge, cancel, partial fill, reject, duplicate retry, disconnect recovery, reconciliation, and kill-plane behavior. Testnet success is not evidence of live safety; it is evidence that the documented adapter contract can be exercised under non-production credentials.

### Gate E: live-capability review, not a deployment approval

A future live review requires independent sign-off for venue semantics, signing and key custody, permission scopes, pre-trade and post-trade risk, reconciliation, surveillance, monitoring, incident response, restart authority, data retention, legal and compliance obligations, and operating procedures. Until that package is approved, the repository must contain no live endpoint or live credential and the runtime must reject `environment: live`.

## 6. Exact repository changes by phase

The paths below are the intended AegisFlux repository changes. They are a concrete target layout, not a claim that these files already exist. The generic skills repositories should be pinned as dependencies or vendored references, never treated as the trading control layer.

### Phase 0: establish authority, provenance, and fail-closed boundaries

**Add or change:**

- `README.md`: state that AegisFlux is paper-first and that live trading is not implemented; document the environment matrix and the no-credential rule for the agent.
- `ARCHITECTURE.md`: add the component boundaries, data flow, authority model, and lifecycle from this roadmap.
- `docs/adr/0001-control-boundaries.md`: record that signal, risk, execution, reconciliation, and kill plane are separate authorities.
- `docs/adr/0002-time-and-replay.md`: define event time, availability time, decision clock, replay semantics, and timezone policy.
- `docs/policies/agent-capabilities.yaml`: enumerate tools by role. `research`, `planning`, `review`, and `AegisFlux` agent roles receive no order or secret capability.
- `docs/policies/environments.yaml`: define research, paper, testnet, and live values. Reject unknown or contradictory values.
- `docs/policies/restart.yaml`: define human acknowledgement, reconciliation, cooldown, and canary requirements.
- `vendor/approved-skills.yaml`: pin the selected `skills` source, commit, checksum, license, and update owner. Correct all package, README, plugin, marketplace, and installer references to the chosen source before consumption.
- `AGENTS.md`: add source-of-truth rules, permission boundaries, prohibited secret access, delegation budgets, required verification commands, authorship and provenance disclosure, and fail-closed behavior.
- `.github/workflows/ci.yml`: add pull-request checks for YAML/front matter, manifest consistency, docs coverage, shell syntax, dependency audit, link checks, lockfile and package/plugin version invariants, and repository-owned tests.
- `.github/workflows/release.yml`: remove direct release authority from ordinary agent changes; require protected-branch checks, immutable commit or artifact provenance, smoke tests, and explicit promotion approval.
- `CODEOWNERS`: require engineering, risk/control, and security ownership for risk policy, execution, kill plane, credentials, and deployment changes.

**Exit criteria:** a clean repository can be installed from one unambiguous pinned source; an agent run cannot access secrets or order tools; CI fails on known metadata drift; main is protected; and the architecture decision record explicitly says that generic skills do not enforce trading safety.

### Phase 1: point-in-time data, replay, and quant baseline

**Add or change:**

- `schemas/market-event.schema.json`, `schemas/quote.schema.json`, `schemas/trade.schema.json`, `schemas/instrument-metadata.schema.json`: require event and availability timestamps, venue, instrument, sequence or source identity, and raw payload reference.
- `packages/market_data/`: implement capture, normalization, clock checks, gap detection, duplicate detection, crossed-book detection, quarantine, and immutable snapshot IDs.
- `packages/features/`: implement only the pre-registered momentum, volume/liquidity, spread/depth, and volatility features with train-only preprocessing.
- `packages/research/`: implement rolling or expanding walk-forward splits, purge and embargo, final chronological test, cost-aware fill simulation, and artifact versioning.
- `research/ledger/README.md` and `research/ledger/experiments.jsonl`: record every specification tested, data version, code commit, costs, metrics, and disposition.
- `schemas/signal-proposal.schema.json`: define `SignalProposal` with component forecasts, weights, disagreement, expected edge, horizon, and evidence IDs.
- `tests/leakage/`, `tests/replay/`, and `tests/fixtures/`: add synthetic future-leak tests and deterministic replay fixtures.
- `evals/quant_cases.jsonl`: add cases for stale data, late data, missing symbols, cost sensitivity, model disagreement, and train/test contamination.

**Exit criteria:** the same snapshot, code, and model artifact reproduce the same signal; every feature passes availability checks; leakage tests pass; costs are explicit; and no research process has credentials or execution permissions.

### Phase 2: AegisFlux decision coordinator and MeTTa risk kernel

**Add or change:**

- `packages/aegisflux/`: implement bounded run creation, request validation, state restoration, tool allowlists, timeout and cost budgets, and structured decision presentation.
- `packages/risk/`: implement authoritative ledger snapshots, hard numerical limits, exposure and rate calculations, expiry checks, and `approved`/`reduced`/`blocked` results.
- `packages/metta/`: load versioned rules, validate typed facts and units, execute deterministically, emit reason codes and proof or explanation objects, and fail closed on errors.
- `policy/metta/risk_rules.metta`: store the first versioned symbolic ruleset. Keep environment authorization and kill state in the rule inputs.
- `schemas/risk-context.schema.json` and `schemas/risk-decision.schema.json`: define the exact facts, units, result states, limits, reasons, policy hash, and expiry.
- `tests/risk/`: cover every limit, missing fact, malformed decimal, stale input, disagreement cap, kill state, policy mismatch, and MeTTa runtime failure.
- `docs/adr/0003-metta-authority.md`: state that MeTTa is inside the risk boundary and cannot access network, secrets, or execution.
- `packages/agent_policy/canonical.md`: define AegisFlux's agent behavior contract, activation and deactivation, default/session/persistent state, precedence after resume or compaction, safety exceptions, and explicit output contracts.
- `packages/agent_policy/adapters/`: add only thin, verified host adapters. Each adapter must preserve existing configuration, be idempotent, and fail safe if optional injection fails.
- `evals/agent_cases.jsonl` and `evals/judge/`: adapt the audited blind evaluation shape to real AegisFlux tools. Include confirmation, delegation, memory restoration, partial failure, external side effect, and unsupported venue question cases.

**Exit criteria:** an AegisFlux run can explain a blocked or reduced decision from immutable evidence; no agent response can change the effective risk decision; MeTTa and numerical gates fail closed; session policy survives compaction without duplicate injection; and all delegation has a recorded depth, child count, timeout, cost, and cancellation path.

### Phase 3: paper execution, ledger, reconciliation, and kill plane

**Add or change:**

- `packages/execution/contracts.ts` or equivalent: define `ExecutionIntent`, allowed order types, collars, participation, deadlines, and idempotency keys.
- `packages/execution/paper/`: implement the deterministic paper venue with latency, spread, fee, slippage, impact, partial-fill, reject, and disconnect scenarios.
- `packages/ledger/`: implement append-only order, fill, balance, and position records with stable client IDs.
- `packages/reconciliation/`: compare internal and venue or simulator state, classify unknowns, block affected scopes, and provide recovery commands that require authorization.
- `packages/kill_plane/`: implement strategy, venue, global block, and cancel/flatten scopes with independent process or permission boundaries.
- `packages/audit/`: implement the event envelope, append-only storage, hash or integrity chain, raw-response references, and replay query.
- `ops/metrics/` and `ops/alerts/`: instrument data, model, portfolio, execution, venue, process, and kill metrics with reason-rich alerts.
- `runbooks/reconciliation.md`, `runbooks/kill-plane.md`, `runbooks/unknown-order-outcome.md`, and `runbooks/restart.md`: provide operator procedures and evidence requirements.
- `tests/execution/`, `tests/reconciliation/`, `tests/kill_plane/`, and `tests/failure_injection/`: cover duplicate retry, partial fill, unknown outcome, disconnect, stale data, burst messages, cancel-all, restart, and over-target attempts.

**Exit criteria:** paper execution never exceeds the approved target; every order can be reconciled or remains blocking; cancel-all works while strategy services are unavailable; replay reproduces decision and lifecycle state; and operational tests pass under bursty and failure conditions.

### Phase 4: True Markets adapter contract and testnet

**Add or change:**

- `adapters/true_markets/README.md`: record the verified API, authentication, signing, environment endpoints, rate limits, order and fill semantics, and known unknowns. Do not fill gaps with assumptions.
- `adapters/true_markets/client/`: implement only the adapter contract. Keep credentials outside the repository and inject them through a scoped secret manager in testnet.
- `adapters/true_markets/fixtures/`: store sanitized raw acknowledgements, rejects, fills, cancels, websocket reconnects, and reconciliation responses.
- `adapters/true_markets/contract_tests/`: exercise create, idempotent retry, acknowledgement, partial fill, cancel, reject, unknown outcome recovery, rate limits, disconnect recovery, and kill-plane cancellation.
- `config/environments/testnet.yaml`: pin the test endpoint, credential scope, allowed instruments, notional cap, and kill-plane dependency. There is intentionally no `live.yaml` in this phase.
- `docs/adr/0004-true-markets-adapter.md`: record the adapter's exact semantic mapping and any unresolved blockers.
- `.github/workflows/testnet-contract.yml`: run fixture and contract tests without printing secrets or allowing production endpoints.

**Exit criteria:** all venue semantics needed by the execution contract are documented; testnet tests pass; all unknown outcomes reconcile; the kill plane cancels and blocks; and the runtime rejects any live endpoint or live environment flag.

### Phase 5: evidence review for any future live capability

**Add or change only after separate approval:**

- `docs/reviews/live-capability-review.md`: capture owners, approvals, evidence, residual risk, and explicit non-approval where any requirement is missing.
- `docs/policies/live_authorization.yaml`: define the human and service authorization matrix, maximum initial notional, allowed instruments, allowed order types, and restart authority.
- `ops/dashboards/live-readiness/`: add reconciliation, execution quality, kill, and incident dashboards only after testnet evidence is accepted.
- `runbooks/live-incident.md`: define notification, stop, cancellation, reconciliation, evidence preservation, and restart procedures.
- Deployment configuration: add live capability only through a protected, manually approved release. Never make it available to planning, coding, review, research, or general AegisFlux agent roles.

**Exit criteria:** none of these changes imply that live trading is safe or legally permitted. They only make the review surface explicit. A missing venue semantic, signing test, credential boundary, risk control, reconciliation test, monitoring signal, or restart approval keeps live capability disabled.

## 7. Reuse decisions from the audited repositories

### Reuse

Adopt the engineering repository's specification, ticket decomposition, test-driven development, diagnosis, documentation, invocation metadata, and promoted-set consistency ideas for changes to AegisFlux. Adopt the ADHD repository's canonical behavior file, reversible session state, separate mode state from effective-context presence, idempotent reinjection, fail-safe optional hooks, defensive configuration integration, provenance disclosures, and blind paired evaluation.[1] [2]

### Adapt

Adapt those workflows to trading-specific acceptance criteria. The review state machine must review an immutable candidate commit in an independent context, not a same-session uncommitted tree that a three-dot diff cannot see. Agent delegation must have hard depth, child, duration, cost, permission, and cancellation budgets. The evaluation gate should keep hard safety blockers absolute while separately classifying impossible harness cases and evaluator defects.[1] [2]

### Do not reuse as authority

Do not use a skill prompt, router, review instruction, agent style policy, or model response as proof of a risk decision. Do not use the generic repository's release workflow as a live deployment path. Do not copy forked URLs or manifests without provenance normalization. Do not allow a planning, coding, research, or review agent to hold live-order permissions. The trading platform, not the agent skills repository, is the system of record for safety.

## 8. Open questions that block later phases

1. What is the exact True Markets product surface: spot, perpetuals, margin, custody, or another instrument? What testnet exists, and how is it isolated from production?
2. What are the exact True Markets semantics for client order IDs, idempotent retries, order types, post-only, reduce-only, partial fills, cancel-all, amend, rejects, websocket sequencing, polling recovery, rate limits, fees, funding, margin, liquidation, and position truth?
3. What signing scheme, key custody model, credential scope, rotation process, and operator approval are required? Can the adapter prove that a testnet credential cannot reach a live endpoint?
4. What is the authoritative clock and decision horizon? What data can be delayed, corrected, or replayed, and how are availability timestamps preserved?
5. Which one or two instruments and venue are in scope for paper and testnet? Are shorting, leverage, funding, and liquidation part of the first scope, or should the system remain spot-only?
6. What are the initial numerical limits for notional, gross and net exposure, leverage, concentration, turnover, order rate, loss, drawdown, stale data, and stress loss? Who owns and approves each limit?
7. What MeTTa runtime and versioning model provide deterministic evaluation, decimal and unit safety, resource limits, sandboxing, proof output, and compatibility tests? What is the fallback when the runtime is unavailable?
8. Which ledger is authoritative during venue outage, and what is the maximum permitted period of unresolved state? Which mismatches block only one strategy or venue, and which trigger a global stop?
9. What storage, retention, access, integrity, and export requirements apply to raw market data, decisions, venue responses, credentials metadata, and incident evidence?
10. What neobrokerage functions are actually in scope, including custody, customer accounts, suitability, KYC, anti-money-laundering, sanctions, surveillance, disclosures, and jurisdictional licensing? These questions require legal and compliance owners; this roadmap does not answer them.
11. Which hosts will AegisFlux support for its agent policy, and what executable load, activation, resume, compaction, and fail-safe tests prove each adapter? Metadata alone is not compatibility evidence.
12. What operator staffing, on-call coverage, incident severity model, and restart authority exist for paper, testnet, and any future live environment?

## 9. Non-goals

This roadmap does not promise a profitable strategy, current factor efficacy, or a target return. It does not authorize live capital, customer funds, custody, brokerage operations, or regulatory claims. It does not build cross-venue smart routing, adaptive market making, deep learning, reinforcement learning, unconstrained model-generated orders, or autonomous risk-policy changes. It does not treat testnet behavior as proof of production safety. It does not replace venue documentation, threat modeling, secrets management, legal advice, compliance review, or human operational authority. It does not turn the audited skills repositories into a trading-control framework.

## 10. Release posture

At the end of Phase 1, AegisFlux is a reproducible research and signal system. At the end of Phase 2, it is a risk-decision system with MeTTa-backed, fail-closed policy evaluation. At the end of Phase 3, it is a paper-trading system with reconciliation, auditability, monitoring, and an independent kill plane. At the end of Phase 4, if the prerequisites are satisfied, it may be a testnet integration. **None of these milestones is production readiness.**

Production readiness cannot be claimed until AegisFlux has verified venue order semantics, authentication and signing, scoped credentials, pre-trade and post-trade controls, idempotent order lifecycle handling, position and balance reconciliation, kill-plane behavior, monitoring, incident response, and the required legal or compliance approvals. The default outcome when any of those facts is missing is `BLOCKED`.

## References

[1]: docs/audits/skills-repo.md "Engineering and process audit of dgithinjibit/skills"
[2]: docs/audits/i-have-adhd-repo.md "Audit of dgithinjibit/i-have-adhd for AegisFlux reuse"
[3]: docs/audits/quant-architecture-research.md "Production quantitative trading architectures for an autonomous crypto-markets agent"
[4]: https://www.nber.org/system/files/working_papers/w25882/w25882.pdf "Common Risk Factors in Cryptocurrency"
[5]: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253 "The Probability of Backtest Overfitting"
[6]: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3275654 "A Backtesting Protocol in the Era of Machine Learning"
[7]: https://www.smallake.kr/wp-content/uploads/2016/03/optliq.pdf "Optimal Execution of Portfolio Transactions"
[8]: https://www.sec.gov/files/rules/final/2010/34-63241fr.pdf "Risk Management Controls for Brokers or Dealers With Market Access"
[9]: https://www.finra.org/rules-guidance/notices/15-09 "Guidance on Effective Supervision and Control Practices for Firms Engaging in Algorithmic Trading Strategies"
[10]: https://www.esma.europa.eu/sites/default/files/library/esma70-872942901-38_qas_markets_structures_issues.pdf "Questions and Answers on MiFID II and MiFIR Market Structures Topics"
[11]: https://www.cftc.gov/LawRegulation/FederalRegister/finalrules/2013-22185.html "Concept Release on Risk Controls and System Safeguards for Automated Trading Environments"
[12]: https://academic.oup.com/rfs/article/33/5/2223/5758276 "Empirical Asset Pricing via Machine Learning"
[13]: https://www.sciencedirect.com/science/article/abs/pii/S0165176518302921 "How Investible is Bitcoin? Analyzing the Liquidity and Transaction Costs of Bitcoin Markets"

---

**Document status:** concrete internal roadmap and control-boundary proposal. It synthesizes the three supplied audits and intentionally leaves venue, credential, signing, regulatory, and production-readiness questions unresolved until verified.

**Author:** Manus AI
