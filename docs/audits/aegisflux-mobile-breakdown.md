# AegisFlux Mobile DApp Shell Audit and Parallel Work Breakdown

**Audit status:** source audit completed; no repository source was modified. The only new artifact is this report. The repository worktree was already dirty before the audit.

## Executive decision

AegisFlux can support a **read-only, paper-first mobile shell**, but it is not yet a mobile DApp integration. The current Next.js page is a visual dashboard backed entirely by hard-coded mock data. The order ticket has no submit handler, and the Rust gateway deliberately returns `EXECUTION_DISABLED` for its trade route. The safe mobile boundary is therefore: **public market snapshots and explainable paper state through a gateway; identity and optional wallet address as session context; no private-key custody, wallet signer, venue credential, or direct venue call in the WebView**.[1] [2] [4]

The implementation should be split into eight lanes. Six lanes can begin in parallel once the contract and packaging decisions are frozen. Offline behavior depends on the session, market, paper, and storage contracts. Testnet execution is a later design-and-contract lane, not a feature to expose in the first mobile build. Integration remains sequential at the gates described below.

> **Non-negotiable authority boundary:** a signal is not an order, a risk decision is not a venue authorization, and a mobile UI response is not an approval. The gateway and paper-control services remain the system of record.[1] [10]

## Audit findings

### Frontend

The page in [`frontend/app/page.tsx`](../aegisflux/frontend/app/page.tsx) renders `marketAssets` and `signals` from [`frontend/lib/mock-data.ts`](../aegisflux/frontend/lib/mock-data.ts). It does not call `NEXT_PUBLIC_GATEWAY_URL`, `/api/v1/market/prices`, or `/api/v1/quant/analyze`. The chart is a fixed SVG, including a fixed BTC label and fixed timestamp. The balance, P&L, portfolio identity, network status, and “Connected” label are also hard-coded. The Buy/Sell controls only change local React state; the execute button has no handler and cannot currently submit anything.

The existing stylesheet has useful responsive breakpoints at 1050px and 700px. It includes a mobile drawer, one-column cards, and hidden lower-priority columns, but there is no rendered-behavior test suite. The mobile layout still needs verification for focus order, keyboard/pointer behavior, chart overflow, safe-area insets, loading/error/offline states, and a native WebView. The frontend has no session provider, wallet adapter, durable cache, offline state machine, deep-link listener, or secure-storage adapter.[6] [7] [8]

### Capacitor and packaging

[`frontend/capacitor.config.json`](../aegisflux/frontend/capacitor.config.json) uses app ID `com.aegisflux.app`, while the README documents `com.aegisflux.truemarkets`. That identity must be resolved before any package is published. The config points Capacitor at `webDir: "out"`, but [`frontend/next.config.ts`](../aegisflux/frontend/next.config.ts) does not enable a static export or define a native server strategy. The frontend package includes `@capacitor/android` but not `@capacitor/ios`; the supported native platforms must be explicit rather than inferred. The current package setup also contains no deep-link, secure-storage, or wallet plugin.

The first mobile release should choose one of two explicit packaging modes: (1) a static Next export into `out` with no server-only runtime dependency, or (2) a separately operated HTTPS web server loaded by Capacitor. The mobile DApp shell should use the first mode unless a documented server requirement proves otherwise. The app ID, scheme, allowed origins, environment labels, and release artifacts must be pinned together.

A baseline `pnpm build` was attempted without source changes. It was blocked during dependency installation by `ERR_PNPM_IGNORED_BUILDS` for `unrs-resolver@1.12.2`; the repository's package policy requires an explicit build approval. This is a verification blocker, not evidence that the application code fails to compile.

### API contracts

The Rust gateway currently exposes:

| Route | Current behavior | Mobile consequence |
|---|---|---|
| `GET /health` | Returns `ok`. | Useful for connectivity probing, but not an authenticated session or service-readiness contract. |
| `GET /api/v1/market/prices` | Calls the public True Markets candle endpoint for BTC, ETH, and SOL, then returns `source`, `network`, and `prices[]`. Each price currently uses `f64`; `volume_24h` is always `0.0`; `as_of` is gateway receipt time. | Safe as a read-only starting seam, but the mobile contract needs explicit freshness, quality, schema version, and decimal-safe representation. The current handler does not honor a symbol query as a filter. |
| `POST /api/v1/quant/analyze` | Accepts `symbols` and `risk_tolerance` and returns simple factor signals with `metta_approved`. | This is analysis output only. It must be displayed as a proposal with evidence and never promoted to an order or approval. |
| `POST /api/v1/trade/execute` | Validates a small request shape, then always returns `EXECUTION_DISABLED` with HTTP 501. | Must not be wired to a mobile control. Paper execution needs a separate, paper-labelled facade over the typed decision and execution contracts. |

The gateway allows only one configured CORS origin by default (`http://localhost:3000`). Browser deployment, local web development, and any web-hosted DApp origin need an explicit allowlist; native requests must not be “fixed” by using a wildcard. The public market-data source is intentionally not account or execution truth. Its current endpoint reports receipt-time availability, while the historical integration records source and raw-payload evidence for replay.[2] [5] [9]

The roadmap and schemas already provide the correct domain vocabulary: `SignalProposal`, `RiskContext`, `RiskDecision`, `ExecutionIntent`, `ExecutionResult`, reconciliation status, and kill-plane state. The missing piece is a mobile-facing read/paper projection that preserves these boundaries instead of flattening them into the current dashboard's mock “Connected” and “Instant” labels.[1] [2] [10]

### Roadmap alignment

The roadmap places the mobile DApp work in the Phase 3 parallel plan as a **read-only gateway and paper portfolio** workstream with no secrets. Its dependency order puts contract tests and paper lifecycle before mobile integration, browser/mobile regression after mobile read-only and paper integration, and the True Markets adapter only after unknown-outcome and kill-plane tests pass.[3]

The roadmap's Phase 4 gate requires documented authentication and signing, endpoint separation, client-order idempotency, order and fill semantics, cancel/recovery behavior, reconciliation, rate limits, and kill-plane behavior before testnet. The mobile shell must consume that adapter through the gateway; it must not become the adapter or hold its credentials.[2]

## Target mobile boundary

The first release should expose four clearly labelled modes:

1. **Disconnected:** no account/session context; public market data may be available if the gateway permits it.
2. **Read-only session:** public address or account display context is available; market data, signals, and paper snapshots can be read; no signing or execution capability exists.
3. **Paper session:** a server-authorized paper profile is available; paper portfolio reads and explicitly paper-labelled previews/actions can be used through the paper facade.
4. **Blocked/offline:** cached data may be viewed with age and provenance labels; all actions that could mutate paper state or create an execution intent are disabled until the gateway, session, data freshness, and reconciliation conditions are valid.

A wallet connection, if eventually used, supplies only public identity and network context to the boundary. A wallet provider or external signer performs any future signing. The WebView never receives a seed phrase, private key, venue API key, JWT signing secret, or raw execution credential.

## Exact parallel work breakdown

The lane owners below are **proposed ownership boundaries**, not existing files. Each lane has a public seam and a finite exit condition. The lanes may use separate branches or worktrees; integration must happen at the contract gates rather than by merging unverified UI assumptions.

### Contract freeze G0 (short blocking foundation)

Before the lanes start, freeze the mobile envelope and environment vocabulary. The minimum shared envelope is `request_id`, `session_id` or anonymous-paper identifier, `environment`, `schema_version`, `source_commit`, `snapshot_id`, `available_at`, `received_at`, and a stable error code. Freeze that `paper` and `testnet` are distinct environments, that unknown is not success, and that `live` is rejected by the mobile runtime. Freeze the app ID and packaging mode as well.

**Owner:** platform/API lead. **Output:** versioned mobile contract document and fixtures, plus the app identity/package decision. **Dependency:** none. **Unblocks:** M1, M2, M3, M5, M6, and M7. **Gate:** contract fixtures validate and contain no live endpoint or credential.

### M1 — Wallet/session boundary

**Owner and proposed ownership:** mobile identity lead; `frontend/lib/session/`, `frontend/lib/wallet/`, `frontend/components/SessionBoundary.tsx`, and session contract fixtures.

**Scope:** implement a provider-neutral session state machine with `disconnected`, `connecting`, `connected`, `expired`, `offline`, and `blocked`. Keep wallet identity separate from application authorization. The first implementation may use an anonymous paper profile or a short-lived server session. A future wallet adapter may expose address, chain/network, and connection status only. Add explicit capability checks so read-only sessions cannot render an execution capability as available. Do not add a signer, seed storage, or direct venue client.

**Public seam:** `SessionBoundary` plus typed `SessionSnapshot { status, account_id?, public_address?, network?, environment, capabilities, expires_at? }`. A session refresh or wallet callback must return a typed result, not an arbitrary URL or provider object.

**Depends on:** G0; M6's storage rules before persistence; M5's callback route only if an external wallet/session provider is selected. It can proceed without M2 or M3 using fixtures.

**Exit evidence:** session transitions are deterministic; expiry removes capabilities; a disconnected session cannot access paper mutation calls; a wallet address is never treated as a signing key; the bundle and logs contain no credential material; Android/WebView and browser fixtures agree.

**Explicit non-goals:** custody, seed phrase import, arbitrary wallet signing, venue authentication, and testnet execution.

### M2 — Read-only market data

**Owner and proposed ownership:** data/API lead with a mobile client owner; `frontend/lib/api/market.ts`, `frontend/lib/market/`, market response fixtures, and a gateway contract change owned by `backend/` or its API-contract location.

**Scope:** replace mock market cards and the fixed chart source with a typed gateway client. Use `GET /api/v1/market/prices` as the read-only seam while the contract is upgraded to carry decimal-safe price/change values, explicit `as_of` and availability/receipt times, source/network, schema version, and quality/freshness status. Model upstream failures, malformed values, empty symbols, and stale snapshots as typed states. Make symbol mapping explicit (`BTC` upstream versus `BTC-USD` display); do not silently infer a different instrument. `volume_24h: 0.0` must be shown as unavailable, not as zero volume, until a real volume contract exists.

**Public seam:** `MarketSnapshotClient.getSnapshot({ symbols, signal }) -> MarketSnapshot | typed error`, where a snapshot includes `snapshot_id`, `environment`, `source`, `network`, `available_at`, `received_at`, and `prices[]`. The UI observes the seam, not the Rust handler's internal HTTP calls.

**Depends on:** G0. It can proceed in parallel with M1, M5, M6, and M7. M4 consumes its snapshot and freshness types.

**Exit evidence:** fixture-backed rendering works for fresh, stale, malformed, partial, and unavailable responses; aborts and timeouts do not leave a false “LIVE” state; the UI displays source and age; no execution route is called; all numeric parsing preserves the gateway's declared precision.

### M3 — Paper portfolio and paper action boundary

**Owner and proposed ownership:** paper-control/API lead; gateway paper facade plus `frontend/lib/api/paper.ts`, `frontend/lib/paper/`, and portfolio components. Existing Python seams are `PaperExecutionVenue.submit/recover`, `AppendOnlyLedger`, `compare`, and `KillPlane.can_submit`.[3] [10]

**Scope:** expose a mobile-safe paper projection rather than connecting the existing quick-trade button to `/api/v1/trade/execute`. Add a read contract such as `GET /api/v1/paper/portfolio` with `environment: paper`, `portfolio_snapshot_id`, `as_of`, base currency, cash/balance, positions, mark prices, realized/unrealized P&L, lifecycle status, reconciliation status, and last blocking reason. If paper actions are in scope, expose a separate paper-only preview/intent facade that causes the server to construct or validate `RiskContext` and `ExecutionIntent`; the client may not fabricate approval, target, idempotency, or fill state. Keep `approved`, `reduced`, `blocked`, `unknown`, and reconciliation states visible.

The current ledger records positions and execution results but has no mobile HTTP projection. The gateway therefore needs a contract adapter; the mobile lane must not reach Python files, the local ledger, or a paper venue directly. No optimistic fill or balance update is permitted. An unknown result remains blocked until reconciliation.

**Public seam:** `PaperPortfolioClient.getSnapshot()` and, only if approved by the API owner, `PaperActionClient.preview/authorize` returning a typed `RiskDecision` or `ExecutionResult`. The UI must show decision ID, policy version, expiry, reason codes, and reconciliation state when present.

**Depends on:** G0 and the Phase 3 paper lifecycle/ledger/reconciliation/kill-plane contracts. M3's read fixture work can run in parallel with M1, M2, M5, M6, and M7; live integration waits for those backend gates.

**Exit evidence:** paper-only environment is stamped on every response; paper snapshots reconcile; duplicate and unknown outcomes are represented; kill-plane or reconciliation block disables action; the old trade route remains unreachable from mobile; a paper action cannot exceed an approved target.

**Explicit non-goals:** live/testnet order routing, wallet signing, custody, or a “fund account” flow that implies real deposits.

### M4 — Offline state and recovery

**Owner and proposed ownership:** mobile platform lead; `frontend/lib/offline/`, cache adapters, and offline UI state components.

**Scope:** define per-resource states `fresh`, `stale`, `offline`, `error`, and `blocked`. Cache only non-secret market snapshots and paper portfolio snapshots with schema version, source, snapshot ID, received time, age, and environment. On resume, revalidate and replace atomically. Allow navigation and last-known viewing offline with a conspicuous age/provenance label. Do not queue paper actions or execution intents by default: an offline submission can produce an unknown outcome and cannot be safely retried. Do not synthesize prices, P&L, balances, or connectivity.

**Public seam:** a pure `ResourceState<T>` store and `ConnectivityPolicy` that determines whether a view is readable or a mutation is blocked. A cache hit must preserve the original snapshot metadata.

**Depends on:** G0, M1 session states, M2 snapshot contract, M3 portfolio contract, and M6 data-class policy. It starts after the contracts are frozen; implementation follows the parallel contract work.

**Exit evidence:** network loss, timeout, app background/resume, clock skew, cache corruption, schema mismatch, and stale data render distinct states; all paper mutation controls are disabled offline; reconnect triggers revalidation; cache never masquerades as live.

### M5 — Deep links and native lifecycle

**Owner and proposed ownership:** Capacitor/native lead; `frontend/lib/deeplinks/`, native project configuration, and allowlist fixtures.

**Scope:** resolve the Capacitor app ID mismatch, choose a production HTTPS Universal Link/App Link domain, and reserve a development custom scheme such as `aegisflux://`. Handle both cold-start initial URL and `appUrlOpen` events. Allow only known routes such as `/markets/:symbol`, `/portfolio`, `/signals/:decisionId`, and a narrowly scoped `/session/callback` if a provider requires it. Validate state/nonce and return-to path for callbacks; reject unknown hosts, routes, symbols, or environment parameters. Deep links must select a view, not grant a capability.

**Public seam:** `DeepLinkRouter.parse(url) -> AllowedRoute | RejectedLink` and one native-to-web event adapter. No component should parse raw URLs independently.

**Depends on:** G0 and the app identity decision. It can run in parallel with M1, M2, M6, and M7; session callback integration is gated by M1.

**Exit evidence:** browser, Android WebView, and cold-start/warm-start paths resolve identically; malicious hosts and encoded route traversal are rejected; a callback cannot skip session validation; no deep link enables paper/testnet mutation; app links are pinned to the intended environment.

### M6 — Secure storage policy and adapter

**Owner and proposed ownership:** security/platform lead; `docs/mobile/secure-storage-policy.md`, `frontend/lib/storage/`, native secure-store adapter, and security fixtures.

**Scope:** publish a data-class matrix. Public market snapshots and non-sensitive UI preferences may use a normal cache. Account-linked paper snapshots require an explicit retention and logout rule. Short-lived session material should remain in memory where possible; if a refresh token is unavoidable, store it only in the platform Keychain/Keystore through a reviewed native adapter, with least privilege, expiry, logout deletion, and no export. Never store wallet seed phrases, private keys, venue credentials, signing secrets, raw bearer tokens in JavaScript storage, or secrets in logs, crash reports, screenshots, analytics, prompts, or the bundle.

The current package has no secure-storage plugin or authentication contract. Select and review the plugin before implementation; do not use `localStorage`, `sessionStorage`, IndexedDB, or an unencrypted file as a secret store. A wallet provider should retain the private key outside the app, and any future gateway signer belongs in a scoped backend service, not Capacitor.

**Public seam:** `SecureSessionStore.get/set/delete` with platform capability detection and fail-closed behavior, plus a separate `PublicCacheStore` that cannot accept secret-class values. Logout and session expiry must be observable events.

**Depends on:** G0; can run in parallel with all initial lanes. M1 and M4 consume its policy. Any provider-specific callback storage also depends on M5.

**Exit evidence:** static and dynamic scans show no secret material in the JS bundle, local storage, logs, or fixtures; rooted/jailbroken-device behavior is documented; expiry/logout deletion is tested; unavailable secure storage blocks session persistence rather than falling back to plaintext.

### M7 — Responsive, browser, and native-WebView tests

**Owner and proposed ownership:** quality lead; `tests/mobile/`, browser fixtures, and CI configuration. The agreed repository test seam is rendered behavior, not internal helpers.[10]

**Scope:** add browser tests for the public UI seams and Capacitor smoke tests for the packaged WebView. Use at least 320x568, 375x667, 390x844, 412x915, 768x1024, and a 1440px desktop viewport. Verify no horizontal scroll, drawer open/close, keyboard focus, accessible labels, safe-area padding, responsive chart, loading/error/offline/blocked states, deep-link routing, session expiry, stale-data labels, and paper-only action boundaries. Add network interception for fresh, stale, malformed, timeout, 401/403, 502, and `EXECUTION_DISABLED` responses. Assert that no browser test issues a venue request and that no execution control is enabled in read-only mode.

**Depends on:** G0 for fixture schema. It can start immediately against current mock fixtures, then move to M1–M6 contracts. It is the final integration witness for the first mobile release.

**Exit evidence:** a repeatable browser/native matrix passes; the build produces the selected Capacitor artifact; accessibility and overflow checks pass; offline/deep-link/security checks run in CI; the baseline `pnpm build` dependency-policy blocker is resolved through the approved package workflow rather than a source bypass.

### M8 — Later True Markets testnet execution boundary (design now, implementation later)

**Owner and proposed ownership:** execution/venue integration lead; `adapters/true_markets/`, gateway execution facade, sanitized fixtures, and contract tests as specified by the roadmap.

**Scope now:** write the mobile-facing capability and lifecycle contract only. The client must understand `testnet` as a separate environment, show submitted/acknowledged/partial/filled/cancelled/rejected/unknown/reconciliation-pending states, and never show success before an authoritative result. The client calls the gateway; the gateway calls a separately scoped adapter. Credentials and signing remain outside the WebView. Keep a feature flag defaulted to disabled and reject `live` in the mobile runtime.

**Implementation later:** only after Phase 3 paper execution, reconciliation, audit, and independent kill-plane gates pass, and after True Markets documents testnet authentication, endpoint separation, client-order IDs, idempotent retry, order types, tick/lot rules, partial fills, cancel-all, websocket/poll recovery, rejects, fees, funding/margin semantics, position truth, and rate limits. Run recorded-fixture and isolated testnet contract tests for create, acknowledgement, duplicate retry, partial fill, cancel, reject, unknown outcome recovery, disconnect, reconciliation, and kill-plane cancellation.[2] [3]

**Public seam:** a gateway-owned `TestnetExecutionClient` contract; the mobile app never receives an adapter credential or signer. The existing `/api/v1/trade/execute` route is not this seam and must remain disabled until the documented gates pass.

**Depends on:** all Phase 3 gates, M1 session authorization, M3 paper lifecycle evidence, M6 storage/security review, M7 regression evidence, and the roadmap's Gate D contract. This lane's contract design can run in parallel; executable testnet work is strictly sequential after the gates.

**Exit evidence:** testnet endpoint and credential scopes are pinned; no production endpoint is reachable; all unknown outcomes reconcile or remain blocked; kill-plane cancellation works independently; mobile feature flag remains off on missing or contradictory configuration.

## Dependency and integration map

| Integration stage | Parallel work | Required result |
|---|---|---|
| **G0 — contract/package freeze** | One short foundation lane | Mobile envelope, environment values, app ID, static/server packaging choice, and no-live rule are frozen. |
| **P1 — parallel contract and adapter work** | M1 wallet/session; M2 market; M3 paper projection; M5 deep links; M6 storage; M7 test fixtures; M8 testnet contract inventory | Each lane has fixtures and a public seam. No lane assumes another lane's internal implementation. |
| **P2 — stateful integration** | M3 gateway paper projection, then M4 offline integration | Session, snapshot, portfolio, and storage state types compose. Offline mutations remain blocked. |
| **P3 — release verification** | M7 browser/native matrix across M1–M6 | Fresh/stale/offline/blocked states, deep links, secure storage, and responsive layout pass in browser and WebView. |
| **G1 — paper mobile release** | Sequential review | Only public market data and paper state are enabled; no wallet signer, venue credential, or testnet action is shipped. |
| **G2 — testnet readiness** | M8 implementation after backend gates | Phase 3 Gate C and Phase 4 Gate D evidence are accepted; capability remains disabled on any unknown. |

## Security gates

1. **Environment gate:** the app carries an explicit `research`, `paper`, or `testnet` label; `live` is rejected. Missing or contradictory endpoint, environment, policy, or kill-plane configuration fails closed.
2. **Authority gate:** the WebView cannot construct a venue order, edit risk policy, override a block, clear a kill state, or turn a signal or natural-language response into approval.[1] [2]
3. **Wallet gate:** the first release is address/session-only. No seed phrase, private key, signer, or arbitrary wallet-sign request enters the WebView. Any future signing is provider-mediated and separately reviewed.
4. **Credential gate:** no venue/API credential or signing secret is shipped in the bundle, stored in browser storage, logged, or returned to the client. A gateway-side credential must be scoped to the selected environment and service.
5. **Storage gate:** secure storage is available before a token is persisted; otherwise persistence is refused. Logout, expiry, reinstall, backup/restore, and device-compromise behavior are documented and tested.
6. **Data-integrity gate:** market responses carry source and age; malformed, stale, quarantined, missing, or ambiguous values cannot render as live or be used for paper mutation. Decimal precision and symbol mapping are explicit.
7. **Offline gate:** cached views are labelled with snapshot age and provenance. Offline or stale state cannot create or queue a paper/testnet intent, and the UI never presents optimistic fills or balances.
8. **Paper-control gate:** paper actions use server-side typed risk and execution contracts. Approved target, expiry, idempotency key, lifecycle state, ledger result, reconciliation, and kill-plane state remain authoritative.
9. **Unknown-outcome gate:** unknown submission or lifecycle results are not retried blindly. The affected instrument/scope remains blocked until reconciliation evidence exists.[10]
10. **Deep-link gate:** only allowlisted HTTPS/custom-scheme routes and hosts are accepted. Session callback state/nonce is validated; a deep link can navigate but cannot grant capability.
11. **Native packaging gate:** app ID, signing identity, web origin, allowed CORS origins, scheme, Universal/App Link domain, and `webDir`/build mode match. No wildcard CORS or production endpoint is introduced to make the shell work.
12. **Testnet gate:** no testnet UI or endpoint is enabled until the paper execution, reconciliation, audit, independent kill-plane, and venue contract tests pass. Testnet credentials cannot reach production, and the runtime rejects live configuration.
13. **Release-evidence gate:** browser, native-WebView, offline, deep-link, secure-storage, dependency-policy, and failure-injection evidence is attached to the release. A passing UI test is not evidence of trading safety.

## Gaps and decisions required before implementation

- Decide whether the first session is anonymous paper, application-account based, or wallet-address based. There is no current auth/session route.
- Resolve `com.aegisflux.app` versus the README's `com.aegisflux.truemarkets`, and decide whether Android only or Android plus iOS is supported.
- Choose static export versus a separately operated web server; `webDir: out` currently has no matching Next export configuration.
- Define the versioned mobile market and paper projection contracts. The current market response uses `f64`, receipt-time `as_of`, a zero placeholder for volume, and no explicit quality field.
- Add an HTTP paper projection over the existing Python paper/ledger/reconciliation seams. Do not expose the local ledger or Python process directly to Capacitor.
- Decide the production HTTPS App Link/Universal Link domain and the development custom scheme. No domain is configured today.
- Select and review a platform secure-store adapter. No secure-storage dependency is currently present.
- Resolve the package build-policy blocker (`unrs-resolver` ignored build) through the repository's approved dependency workflow before treating browser/native build evidence as valid.
- Define account/portfolio retention, export, deletion, and privacy requirements before caching account-linked paper state.
- Keep the True Markets execution contract blocked until the roadmap's open venue, signing, reconciliation, and operational questions are answered.[2]

## Recommended test seams

The mobile work should test these interfaces rather than implementation details:

1. `SessionBoundary` state transitions and capability projection.
2. `MarketSnapshotClient.getSnapshot` with recorded gateway fixtures.
3. `PaperPortfolioClient.getSnapshot` and the paper decision/action facade.
4. `ResourceState<T>` cache/read policy and reconnect revalidation.
5. `DeepLinkRouter.parse` and the Capacitor initial-url/event adapter.
6. `SecureSessionStore` fail-closed behavior plus `PublicCacheStore` data-class enforcement.
7. Rendered browser/WebView behavior at the viewport and network matrix.
8. Gateway-to-paper public seams backed by `PaperExecutionVenue`, append-only ledger, reconciliation comparison, and `KillPlane.can_submit` fixtures.
9. The later gateway-owned testnet execution seam against sanitized contract fixtures, never against a mobile-held credential.

## References

[1]: ../aegisflux/ARCHITECTURE.md "AegisFlux architecture and authority boundaries"
[2]: ../aegisflux/docs/AEGISFLUX_ROADMAP.md "AegisFlux roadmap and release gates"
[3]: ../aegisflux/docs/PHASE3_PARALLEL_PLAN.md "AegisFlux Phase 3 parallel plan"
[4]: ../aegisflux/README.md "AegisFlux repository README and current API contract"
[5]: ../aegisflux/backend/src/main.rs "AegisFlux Rust gateway implementation"
[6]: ../aegisflux/frontend/capacitor.config.json "AegisFlux Capacitor configuration"
[7]: ../aegisflux/frontend/app/page.tsx "AegisFlux Next.js dashboard page"
[8]: ../aegisflux/frontend/app/globals.css "AegisFlux responsive dashboard stylesheet"
[9]: ../aegisflux/docs/integrations/true-markets-market-data.md "True Markets public market-data integration notes"
[10]: ../aegisflux/CONTEXT.md "AegisFlux domain context and agreed public test seams"

---

**Author:** Manus AI  
**Artifact:** `/home/ubuntu/audits/aegisflux-mobile-breakdown.md`
