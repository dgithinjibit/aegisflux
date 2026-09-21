# AegisFlux Phase 3 Audit and Vertical-Slice Breakdown

**Audit target:** `/home/ubuntu/aegisflux`  
**Audit date:** 2026-09-21  
**Scope:** paper execution intent, idempotency, order lifecycle, ledger, reconciliation, partial fills, unknown outcomes, and an independent kill plane.  
**Method:** source and test inspection only. No repository source was modified.

## Executive conclusion

Phase 3 is **partially implemented but not exit-ready**. The working tree contains a useful paper-only demonstration: typed `ExecutionIntent`, deterministic fills, injected rejects and disconnects, an append-only JSONL ledger, basic reconciliation classification, and an in-memory kill-plane API. The focused Phase 2 and Phase 3 tests pass (`10` tests, `OK`). These tests do not establish the roadmap's Gate C. The implementation remains process-local, has no durable recovery protocol, and does not yet provide a complete order/fill/balance lifecycle or an independently operated cancel/flatten plane.

The highest-risk gaps are **durability and authority gaps**, not missing UI polish. Idempotency is held in an in-memory dictionary, the ledger does not replay on restart and double-counts a repeated result, unknown outcomes cannot be recovered beyond returning the cached unknown result, and the kill-plane scope arguments are ignored. The repository also lacks the planned `packages/audit/`, `ops/alerts/`, and dedicated `tests/execution/`, `tests/reconciliation/`, `tests/kill_plane/`, and `tests/failure_injection/` surfaces. The Phase 3 files and roadmap are untracked in the audited working tree; `HEAD` is `b015743` (`Add bounded AegisFlux decision coordination`). Therefore, the current Phase 3 claim is not reproducible from the checked-out commit until these files are integrated and reviewed.

**Release recommendation:** keep the system paper-only, do not enable a True Markets adapter, and do not describe Phase 3 as complete. Implement the slices below in dependency order. Gate each slice at its public seam, then run the end-to-end failure matrix before considering a testnet contract.

## Evidence inspected

| Area | Current evidence | Audit interpretation |
| --- | --- | --- |
| Roadmap and planned gate | `docs/AEGISFLUX_ROADMAP.md:320-334` defines Phase 3 artifacts and Gate C | The intended gate explicitly requires idempotent submission, duplicate detection, partial fills, unknown recovery, cancel/replace, reconciliation, disconnect/restart, cancel-all, burst/rate tests, and no over-target exposure. |
| Execution contract | `packages/execution/contracts.py:36-82` | The type has the main paper fields and a deterministic key, but it does not represent an approved risk decision, venue order ID, order version, fill IDs, raw responses, or expiry semantics. Several numeric/time fields are not validated. |
| Paper venue | `packages/execution/paper.py:15-58` | Deterministic fee/spread/slippage, fill ratio, reject, collar, and disconnect injection exist. The state is in memory; there is no durable venue journal, cancel/replace, latency/impact/liquidity model, rate limit, or recovery query that can change an unknown result. |
| Ledger | `packages/ledger/ledger.py:13-48` | JSONL append is present, but initialization does not replay the file, results are not deduplicated, there is no hash chain or fsync boundary, and balances/fills/order transitions are not modeled separately. |
| Reconciliation | `packages/reconciliation/reconcile.py:12-34` | A single position comparison can return matched, mismatch, or blocked. It cannot compare order/fill/balance evidence, persist a blocked scope, or authorize and record recovery. |
| Kill plane | `packages/kill_plane/plane.py:8-47` | Strategy, venue, global, and cancel-flatten labels exist. The implementation is an in-memory map with no independent process, persistence, ACL, cancellation action, flatten action, heartbeat, or resume protocol. `strategy` and `venue` arguments are not used to scope a stop. |
| Operational controls | `runbooks/*.md`, `ops/metrics/README.md` | The runbooks state the correct fail-closed intent, but they are not backed by durable control commands or evidence storage. Metrics documentation is declarative; instrumentation and alerts are not implemented. |
| Tests | `packages/test_phase3.py` | Five tests cover one idempotent retry, collar rejection, one unknown result, one ledger append, and a global kill flag. They do not cover restart, key collision, lifecycle transitions, cumulative partial fills, balances, mismatch recovery, scope matching, cancel-all execution, or independent operation. |

The focused command `python3 -m unittest packages.test_phase3 packages.test_phase2` passes. A broader selected command that also loaded `services.test_quant_adapter` failed during test discovery because `services/test_quant_adapter.py` imports `quant_adapter` as a top-level module. This is a separate repository test-harness issue, but it means the broader test invocation is not clean evidence for release.

## Current implementation findings

### What is already useful

`ExecutionIntent.create` computes a stable SHA-256 client key from the decision, instrument, target, current position, reference price, and deadline. The paper venue returns the same cached `ExecutionResult` for a repeated key, prevents a single fill from exceeding the requested delta, applies configurable fees and price adjustments, rejects a collar breach, and retains an injected disconnect as `UNKNOWN`. These behaviors are valuable red tests for the first vertical slices.

The ledger uses a separate intent event and execution-result event, and the reconciliation function correctly treats an unknown lifecycle or absent observation as blocking rather than as a fill or rejection. The roadmap and runbooks also establish the right authority boundary: execution must operate on an approved delta, unknown outcomes must not be blindly retried, and a kill must not auto-resume after a process restart.

### Blocking gaps

1. **Intent authority and validation are incomplete.** The current constructor accepts no `RiskDecision` object or decision integrity marker. It only checks that an instrument and non-empty deadline exist, and that target, current position, reference price, and collar values are finite. It does not parse the deadline, enforce expiry, validate `max_slippage_bps` or `participation_limit`, verify venue/instrument metadata, or prove that the requested delta is the delta from the current approved target. The idempotency key omits order type, collar, slippage, participation, environment, and other execution constraints, so materially different intents can share a key if the key is reused through another construction path.

2. **Idempotency is not durable or conflict-safe.** `PaperExecutionVenue._results` is process memory. Restarting the venue loses the key/result map. There is no atomic persistent claim, concurrent-submit test, or `same key/different payload` conflict. The ledger also has no idempotency index, so replaying `record_result` can double-count position.

3. **The lifecycle is a result enum, not a durable state machine.** `ACCEPTED` exists but is never emitted. There are no `SUBMITTED` or `ACKNOWLEDGED` records, no transition validation, no venue order ID, no order version, no cancel/replace, no raw response reference, and no event sequence. A partial fill is returned as one aggregate result rather than a cumulative sequence of uniquely identified fills and remaining quantity.

4. **Partial fills are not fully modeled.** `fill_ratio` produces one fill. There is no remainder state, cancel of the remainder, multi-fill average price, per-fill fee, fill deduplication, participation against displayed/traded liquidity, or balance impact. The current position update is correct only for the one `record_result` call that the test makes.

5. **The ledger is append-only in file mode but not replay-safe.** It appends JSON lines but does not load existing events into `position` in `__init__`, does not verify event integrity, does not fsync or define a crash boundary, and does not separate order, fill, balance, and position projections. It has no durable event envelope with run/request/decision/policy/environment links. A repeated execution result is appended again and applied again.

6. **Unknown outcomes cannot transition to evidence-backed resolution.** `recover` returns the cached result or a new `UNKNOWN`; it does not query a simulator/venue by client order ID, record the raw response, distinguish unknown submission from unknown fill, or reconcile the resulting order and balance. The runbook correctly says not to retry blindly, but the code has no recovery command or blocked-scope store.

7. **Reconciliation is too narrow to be authoritative.** `compare` accepts one internal position, one observed position, and one lifecycle status. It does not compare intent/order/fill/balance totals, fees, open remainder, or venue sequence. It returns no strategy or venue scope, no incident ID, no evidence reference, and no durable block/clear operation. Mismatches cannot be escalated by policy.

8. **The kill plane is not independent and its scope behavior is incorrect.** `KillPlane` is an in-process object. It has no separate permission boundary, persistence, heartbeat, audit event, operator authentication, cancellation client, or flatten workflow. `can_submit(strategy, venue)` does not inspect either argument; any active `STRATEGY` state blocks every strategy and any active `VENUE` state blocks every venue. `CANCEL_FLATTEN` only makes `cancel_all_required()` return true; no cancel-all or separately authorized bounded flatten is performed. There is no durable acknowledgement, cooldown, or prevention of unauthorized clearing.

## Exact vertical-slice breakdown

Each slice below is intentionally end-to-end at one public seam. A slice is complete only when its contract, durable evidence, failure behavior, and tests land together. Internal refactors without the stated seam do not count as completion.

### Slice V0 — Approved execution intent and authority boundary

**Purpose.** Convert one non-expired Phase 2 risk decision into exactly one paper execution intent without allowing the agent, signal, or execution venue to expand exposure.

**Owned seam and artifacts.** Add an execution-intent builder/validator adjacent to `packages/execution/contracts.py`, with a public `build_intent(risk_decision, ledger_snapshot, kill_snapshot, venue_snapshot, clock)` and `validate_intent(intent)` API. Keep the input as the typed risk decision, not a natural-language response.

**Required contract.** The intent must carry `run_id`, `request_id`, `decision_id`, `decision_integrity_hash`, `policy_version`, `environment`, `venue`, `instrument`, `current_position`, `approved_target`, signed or canonical `delta`, allowed order types, side, reference price, absolute collar, maximum slippage, participation and message limits, deadline, intent version, and idempotency key. The builder must reject `BLOCKED`, expired, mismatched-policy, stale-ledger, active-kill, non-paper, malformed-decimal, unsupported-symbol, and over-target inputs. A reduced decision produces only the reduced target.

**Acceptance tests.** Test blocked and reduced decisions, deadline before/at/after the decision clock, stale ledger, policy hash mismatch, malformed units, negative/oversized target, unsupported order type, collar inversion, and an attempt to submit a delta larger than the approved delta. Rebuilding the same canonical input must produce the same fingerprint.

**Exit evidence.** One immutable intent record exists before submission. It contains enough data to prove the authority chain from risk approval to permitted delta. No venue call is possible without this record.

### Slice V1 — Durable idempotent submission

**Purpose.** Make retry safe across process replacement and make key misuse fail closed.

**Owned seam and artifacts.** Add an `IdempotencyStore` with `claim_or_replay(key, canonical_intent)` and a persistent result index. The paper venue public seam remains `submit(intent)`, but it must use the store atomically.

**Required behavior.** The client order ID is derived from a canonical serialization of every submission-affecting field, including environment, venue, instrument, decision ID, intent version, side, quantity/delta, order type, collar, participation, deadline, and policy hash. The first claim binds key to the canonical payload. A retry with the same key and byte-equivalent payload returns the exact durable prior result. A retry with the same key and different payload returns `IDEMPOTENCY_CONFLICT` and cannot call the venue. A restart reloads the binding before accepting new work. Concurrent claims yield one owner and one result.

**Acceptance tests.** Run duplicate retries before and after restart, two concurrent submits, same-key/different-payload conflict, distinct-intent distinct-key, durable result replay, and an interrupted write/recovery test. Add a metric and audit event for every retry and conflict.

**Exit evidence.** The venue can demonstrate at-most-one accepted order per key, including after process restart. Unknown results remain replayable but are never silently re-submitted.

### Slice V2 — Durable paper order lifecycle

**Purpose.** Replace the current one-call enum with a deterministic order state machine and explicit venue reports.

**Owned seam and artifacts.** Implement `PaperExecutionVenue.submit`, `poll`, `cancel`, `replace`, and `recover` against a deterministic clock/event queue. Add lifecycle events under `packages/execution/` and record the raw simulator response reference. The allowed state graph is:

`PLANNED -> SUBMITTED -> ACKNOWLEDGED -> PARTIALLY_FILLED -> FILLED`; from `SUBMITTED` or `ACKNOWLEDGED`, the order may become `REJECTED`, `CANCELLED`, or `UNKNOWN`; from `PARTIALLY_FILLED`, only `FILLED`, `CANCELLED`, `UNKNOWN`, or a valid replacement transition is allowed.

**Required behavior.** Every transition has an event ID, sequence, client order ID, venue order ID, timestamp, prior state, next state, reason code, and raw response reference. The simulator must expose deterministic latency, spread, slippage, impact, price collar, fees, rate/message limits, deadline behavior, and order-size/participation constraints. It must never execute beyond the approved quantity.

**Acceptance tests.** Cover acknowledgement, reject, collar breach, deadline expiry, cancel before and after acknowledgement, replace with a new version, repeated venue report, out-of-order report, rate burst, and reconnect/poll recovery. Invalid state transitions must be rejected and audited.

**Exit evidence.** A replay of lifecycle events reproduces the exact state and terminal/non-terminal status. `ACCEPTED` is either a real transition with a defined meaning or removed from the public contract; it cannot remain an unused status.

### Slice V3 — Partial fills and remainder control

**Purpose.** Model fills as first-class events and make the remaining quantity safe to cancel or complete.

**Owned seam and artifacts.** Add `FillEvent` and an order aggregate with requested quantity, cumulative filled quantity, remaining quantity, weighted average price, fee totals, and fill sequence. Keep each fill uniquely identified. Add `cancel_remainder(order_id)` and, if replacement is allowed, a versioned `replace(order_id, new_constraints)`.

**Required invariants.** For every order, `0 <= cumulative_fill <= abs(approved_delta)`. The sum of unique fills equals cumulative fill. A retry or duplicate venue report cannot increase the sum. Fees are recorded per fill with asset and calculation basis. A partial order remains exposed until the remainder is cancelled, filled, or explicitly placed in an unknown recovery state. The ledger position changes only from accepted unique fills.

**Acceptance tests.** Use at least three fills with different prices and fees; verify weighted average price and cumulative quantity. Test a fill that exactly reaches the target, a fill that attempts to exceed it, duplicate fill IDs, cancel remainder, replace remainder, partial plus disconnect, and partial plus restart. Verify no path creates position beyond the approved target.

**Exit evidence.** The order lifecycle, ledger position, balance/fee projection, and reconciliation input all agree for multi-fill and cancelled-remainder cases.

### Slice V4 — Append-only event ledger and replay

**Purpose.** Make order, fill, balance, position, intent, reconciliation, and kill evidence durable and replayable.

**Owned seam and artifacts.** Extend `packages/ledger/` with an event envelope containing event ID, event type, run/request/decision IDs, client and venue order IDs, instrument, strategy, venue, sequence, event time, recorded time, source, schema version, payload, and previous hash. Expose `append(event)`, `replay(stream/scope)`, and `snapshot(scope)`.

**Required behavior.** Append must validate schema, write atomically with a defined durability boundary, and reject duplicate event IDs. Initialization must replay the file or database before accepting new submissions. Derived positions and balances must be projections, not mutable authority. Corrections are new linked events. An integrity verifier must detect truncation, reordering, duplicate sequence, and hash-chain breaks.

**Acceptance tests.** Restart after each lifecycle state; replay an order with multiple fills and a cancel; replay repeated results and duplicate fill events; crash between append and projection update; tamper with a line; verify deterministic snapshot and event hash. Verify that recording the same result twice does not double-count position.

**Exit evidence.** A clean process replacement reconstructs the same order, fill, balance, and position state before any new intent is admitted. The audit can reconstruct why the intent existed and what the venue reported.

### Slice V5 — Unknown outcome recovery

**Purpose.** Make a submission or fill with uncertain delivery a durable, explicitly blocked state until authoritative evidence resolves it.

**Owned seam and artifacts.** Add `UnknownOrderRecord`, `RecoveryQuery`, and `recover_by_client_order_id` to `packages/execution/` or a dedicated recovery module. Integrate with reconciliation and the kill plane. Preserve the request, canonical intent, transport error, timestamps, retry count, and raw response reference.

**Required behavior.** A timeout, disconnect after accept, lost acknowledgement, or ambiguous cancel becomes `UNKNOWN_PENDING`; it does not become rejected, filled, or retriable. The affected strategy/instrument/venue scope is blocked. Recovery queries the simulator or future venue by stable client order ID and records one of: authoritative rejected/not-found under a documented venue rule, acknowledged with zero or more fills, cancelled, or still unknown. A resolved order is not executable again until ledger and venue state are matched. If an operator-approved recovery is needed, it must include operator identity, reason, scope, evidence reference, and a new decision/request ID; it may not erase the original event.

**Acceptance tests.** Cover disconnect before acknowledgement, disconnect after acceptance, unknown partial fill, repeated recovery query, recovery after restart, absent response, conflicting responses, and a blind retry attempt. Confirm that the blind retry is denied and that the affected scope remains blocked until a matched reconciliation result exists.

**Exit evidence.** Every unknown has a durable owner, next action, evidence trail, and blocking scope. No recovery path infers a fill from absence of a response.

### Slice V6 — Order, fill, balance, and position reconciliation

**Purpose.** Compare the complete internal projection with authoritative simulator/venue observations and persist the result.

**Owned seam and artifacts.** Replace the scalar `compare` contract with `reconcile(scope, ledger_snapshot, venue_snapshot, lifecycle_events)`. Return a durable result containing status, scope, compared event IDs, order/fill/balance/position deltas, reason codes, incident ID, recovery requirement, and operator authorization state.

**Required behavior.** Reconciliation distinguishes `MATCHED`, `MISMATCH`, `UNKNOWN`, and `BLOCKED`. It compares open orders, terminal status, unique fills, cumulative quantities, average prices, fees, balances, and positions. Unknown or mismatch blocks the smallest safe scope (strategy plus instrument plus venue) and escalates to venue/global stop according to policy. Only a matched result can clear a scope. Recovery commands are append-only and cannot mutate historical ledger facts.

**Acceptance tests.** Test exact match, position mismatch, balance/fee mismatch, missing fill, duplicate venue fill, stale venue snapshot, open partial order, unknown lifecycle, scope-specific block, escalation to global block, authorized clear, unauthorized clear, and restart with unresolved blocks.

**Exit evidence.** The operator can answer which orders and fills are unresolved, what scope is blocked, what evidence was compared, and why new execution is or is not permitted.

### Slice V7 — Independent kill, cancel, and bounded flatten plane

**Purpose.** Stop new exposure and cancel working orders even if AegisFlux, the signal service, or the execution coordinator is down.

**Owned seam and artifacts.** Implement `packages/kill_plane/` as a separately operated service/process or separately permissioned control endpoint. Expose `activate(scope, selector, reason, authorized_by)`, `can_submit(strategy, venue, instrument)`, `cancel_all(selector)`, `request_bounded_flatten(selector, authorization)`, `acknowledge_recovery(...)`, and `snapshot()`.

**Required behavior.** `STRATEGY` affects only the selected strategy; `VENUE` affects only the selected venue/instrument; `GLOBAL` blocks all new orders; `CANCEL_FLATTEN` invokes cancel-all and permits only a separately authorized, bounded risk-reduction action. State is durable, timestamped, tamper-evident, and loaded before submissions. The plane has an ACL independent of the strategy process, a health/heartbeat contract, fail-closed behavior when unavailable, and no automatic clear or resume. Clearing requires human authorization, healthy data and venue state, matched reconciliation, cancellation confirmation, cooldown, and an explicit new run.

**Acceptance tests.** Stop one strategy while another remains paper-eligible; stop one venue while another remains eligible; activate global stop; activate cancel-flatten and verify all working orders receive cancel requests; verify bounded flatten cannot increase exposure; kill the strategy process and operate the plane; restart the plane and retain state; deny unauthorized clear; deny submission when the plane heartbeat is stale; verify no automatic resume.

**Exit evidence.** With the coordinator unavailable, an authorized operator can block and cancel. With the kill plane unavailable, execution fails closed. Scope selectors are enforced rather than merely recorded.

### Slice V8 — Audit, observability, replay, and Gate C integration

**Purpose.** Join the slices into one replayable paper run and prove the operational gate rather than only unit behavior.

**Owned seam and artifacts.** Add the planned `packages/audit/` event-envelope/query surface, `ops/metrics/`, `ops/alerts/`, and dedicated test directories. Connect intent, idempotency, lifecycle, fills, ledger, recovery, reconciliation, and kill events through one hash/integrity chain. Alert on unknowns, mismatches, evidence-write failures, stale kill heartbeats, over-target attempts, reject/cancel bursts, and global/cancel-flatten activation.

**Required behavior.** A replay query for a `run_id` returns the risk decision, intent, every submission and retry, all venue reports and raw references, fills and fees, ledger snapshots, reconciliation result, kill events, and final state. Evidence-write failure prevents submission. Metrics are observational and cannot approve execution.

**Acceptance tests.** Run the complete matrix under normal, duplicate, partial-fill, reject, collar, disconnect, restart, burst, mismatch, and kill-plane scenarios. Compare replayed position and lifecycle with live projections. Run tests while the strategy process is stopped and while the kill plane is active. Require a clean focused suite plus the repository's broader test/build checks; fix the existing `services.test_quant_adapter` import failure before calling the release gate clean.

**Exit evidence.** Gate C is satisfied only when all of the following are demonstrated: no over-target exposure; durable idempotent retry; multi-fill and remainder handling; unknown recovery; cancel/replace; complete reconciliation; restart recovery; independent cancel-all; scope-correct kill behavior; reason-rich alerts; and deterministic replay.

## Dependency order

1. **V0** depends on the Phase 2 risk decision, authoritative ledger snapshot, policy hash, a monotonic/UTC clock contract, instrument metadata, and kill/venue health snapshots.
2. **V1** depends on V0's canonical intent and a durable store with atomic write semantics.
3. **V2** depends on V0 and V1, plus a deterministic clock and paper venue model.
4. **V3** depends on V2's order identity and transition/event sequence.
5. **V4** depends on V0-V3 event contracts and becomes the restart authority before V5-V8 are enabled.
6. **V5** depends on durable client IDs, venue recovery lookup, V4 replay, and a blocked-scope mechanism.
7. **V6** depends on V4 and V5 and on authoritative order/fill/balance/position observations.
8. **V7** can be developed in parallel after the selector and authorization contract is fixed, but V2, V5, V6, and V8 must consume its durable `can_submit` and stop state before any Gate C sign-off.
9. **V8** depends on every prior slice and is the integration gate. It must run before any True Markets testnet adapter work.

## Test seams and failure matrix

The public seams should be tested at boundaries rather than through private dictionaries or implementation details:

| Seam | Required test families |
| --- | --- |
| `build_intent` / `validate_intent` | approval authority, reduced target, expiry, malformed units, policy mismatch, stale snapshots, over-target attempt |
| `claim_or_replay` / `submit` | duplicate retry, same-key conflict, concurrency, restart, unknown replay, evidence-write failure |
| `submit` / `poll` / `cancel` / `replace` | state graph, acknowledgements, rejects, collar, deadline, cancel, replacement, rate limits, out-of-order responses |
| `FillEvent` aggregate | multiple fills, duplicate fill, weighted price, fees, remainder, cancel remainder, over-target attempt |
| `append` / `replay` / `snapshot` | crash recovery, tamper detection, deterministic projection, duplicate event, hash-chain verification |
| `recover_by_client_order_id` | disconnect before/after accept, unknown partial, restart recovery, repeated query, conflicting venue evidence, no blind retry |
| `reconcile` | order/fill/balance/position match, mismatch, unknown, scope block, escalation, authorized clear, restart with unresolved scope |
| kill-plane API | selected strategy/venue, global block, cancel-all, bounded flatten, strategy outage, plane restart, stale heartbeat, ACL, no auto-resume |
| end-to-end run replay | normal, partial, reject, unknown, mismatch, restart, kill, burst, and evidence-write failure scenarios |

## Security and control gates

The following are release blockers, not optional hardening:

1. **Paper-only environment gate:** no live endpoint or live credential; a non-paper intent is rejected by the paper path; the agent has no secret or venue-order authority.
2. **Decision authority gate:** only a valid, unexpired, integrity-checked Phase 2 decision can produce an intent; execution cannot increase the approved target.
3. **Idempotency gate:** canonical key binding is durable and conflict-safe; same key cannot create a second accepted order, including after restart.
4. **Durability gate:** the event ledger is append-only, integrity-verifiable, replayable, and authoritative before new submissions after restart.
5. **Unknown-outcome gate:** no blind retry, fill inference, or scope unblock without authoritative recovery and matched reconciliation.
6. **Reconciliation gate:** unresolved order, fill, balance, or position state blocks the affected scope; only evidence-backed matched state can clear it.
7. **Kill-plane gate:** strategy/venue/global/cancel-flatten scopes are selector-correct, separately permissioned, persistent, fail-closed on heartbeat loss, and able to cancel working orders while the strategy is down.
8. **Flatten gate:** cancel/flatten cannot create net new risk; any risk reduction is bounded, separately authorized, and recorded.
9. **Observability gate:** every submission, retry, response, fill, recovery, mismatch, kill, restart, and evidence-write failure has a durable reason-rich record.
10. **Test gate:** the focused failure matrix, repository test suite, build, and restart checks pass. The known `services.test_quant_adapter` import error must be resolved or explicitly isolated before claiming a clean repository gate.
11. **Promotion gate:** passing paper Gate C does not authorize testnet or live trading. The True Markets contract, credentials, signing, and venue semantics remain a separate later gate.

## Recommended issue split

Create one reviewable ticket per slice, with the public seam and exit evidence in the ticket title. Do not merge an internal-only implementation ticket that leaves its contract tests for later. The suggested sequence is `V0 -> V1 -> V2 -> V3 -> V4 -> V5 -> V6`, with `V7` developed in parallel but integrated before V8, then one protected `V8` release-gate change. The first implementation pass should preserve the current deterministic paper tests as regression tests while adding the missing red tests before replacing the in-memory behavior.

## References

[1]: docs/AEGISFLUX_ROADMAP.md "AegisFlux roadmap, Phase 3 scope, Gate C, and release posture"
[2]: docs/PHASE3_PARALLEL_PLAN.md "AegisFlux Phase 3 parallel workstreams and dependency order"
[3]: ARCHITECTURE.md "AegisFlux authority boundaries, lifecycle, and current release posture"
[4]: packages/execution/contracts.py "ExecutionIntent and ExecutionResult contract"
[5]: packages/execution/paper.py "Deterministic paper execution venue"
[6]: packages/ledger/ledger.py "Append-only paper order, fill, balance, and position ledger"
[7]: packages/reconciliation/reconcile.py "Reconciliation classification and fail-closed comparison"
[8]: packages/kill_plane/plane.py "In-memory kill-plane controls"
[9]: packages/test_phase3.py "Current Phase 3 tests"
[10]: runbooks/unknown-order-outcome.md "Unknown paper order outcome procedure"
[11]: runbooks/reconciliation.md "Reconciliation procedure"
[12]: runbooks/kill-plane.md "Independent kill-plane procedure"
[13]: runbooks/restart.md "Restart and resume procedure"
[14]: ops/metrics/README.md "Required Phase 3 metrics and alerts"

---

**Audit status:** source-grounded design and gap assessment. **No source files were modified.**

**Author:** Manus AI
