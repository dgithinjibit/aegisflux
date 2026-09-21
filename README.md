# AegisFlux

AegisFlux is a paper-first trading-control platform for verified market data, deterministic risk decisions, and auditable execution research. It is designed as a startup foundation, not as a demo that pretends to have an account, signals, or venue access.

The product combines public market-data ingestion, replayable quantitative research, typed risk controls, paper execution, reconciliation, auditability, and an independent kill plane. A future True Markets adapter will be added only after its testnet contract, authentication, signing, order lifecycle, reconciliation, and failure semantics are verified.

## Current release posture

The current repository contains the initial dashboard, Rust gateway contract, quant adapter, and MeTTa prototype. It is **not production trading-ready**. The live environment is intentionally unavailable. The implementation sequence is paper-first: reproducible data and replay; AegisFlux decision coordination; MeTTa risk; paper execution and reconciliation; an independent kill plane; then a documented True Markets testnet adapter.

See [the source-grounded roadmap](docs/AEGISFLUX_ROADMAP.md) and [the architecture](ARCHITECTURE.md) before adding integrations.

## Architecture

| Module | Location | Responsibility |
| --- | --- | --- |
| Next.js dashboard | `frontend/` | Verified public market snapshots and explicit account, signal, and execution states |
| Rust gateway | `backend/` | Axum API, CORS, order validation, and public price proxy contract |
| Quant adapter | `services/` | Compatibility adapter; the Phase 1 baseline lives in `phase1/quant_baseline.py` |
| MeTTa reasoner | `metta/` | Volatility, risk tolerance, liquidity, and explainability rules |
| Phase 1/2 engine | `phase1/`, `packages/` | Public-data replay, quant baseline, typed risk, bounded coordinator, paper simulation, and evidence |
| Evaluations | `evals/` | Bounded AegisFlux safety and authority cases |

## Product boundaries

AegisFlux may coordinate bounded runs, request signals, request risk evaluation, explain structured outcomes, and manage paper runs. It may not read secrets, construct arbitrary venue orders, edit risk policy at runtime, override risk blocks, or restart after a kill. Signals are not orders. Natural-language responses are not approvals. MeTTa receives typed facts only and cannot access a venue or secret.

## Local execution

1. Install Node.js 20+, pnpm, Rust stable, and Python 3.11+.
2. Copy `.env.example` to `.env` for local research/paper work. Never commit venue credentials or place them in the browser, mobile bundle, MeTTa facts, agent prompts, or logs.
3. Install dependencies:

   ```bash
   pnpm install
   pnpm --dir frontend install
   ```

4. Run both services:

   ```bash
   pnpm dev
   ```

   The dashboard runs at `http://localhost:3000`; the gateway health check is `http://localhost:8080/health`.

5. Run verification:

   ```bash
   pnpm test
   pnpm build
   ```

## Current API contract

- `GET /api/v1/market/prices` now reads the public True Markets REST candle endpoint and returns a read-only normalized snapshot. Historical ingestion and replay use `phase1/` and `data/replay/` with decimal-safe timestamped points.
- `POST /api/v1/trade/execute` is explicitly disabled and returns `EXECUTION_DISABLED`. The local paper venue is available only through the Phase 1 harness until execution, reconciliation, and kill-plane gates pass.
- `GET /api/v1/agent/status`, `POST /api/v1/paper/intent`, and `POST /api/v1/paper/kill` are Rust-owned paper-agent endpoints. They own paper positions, idempotency, and kill state in the server process; they never call a trading venue.
- There is intentionally no public quant-analysis endpoint. Research outputs must come from the replayable Phase 1/quant contracts and are not presented as live signals.
- `python3 -m phase1.cli validate --input <fixture>` runs walk-forward folds, point-in-time availability/leakage checks, and disagreement evidence. Calibration is diagnostic-only and never approves a signal. Batch-captured fixtures are expected to block when their `available_at` timestamps are after the historical decision clock.

## Capacitor

The web app is preconfigured with app ID `com.aegisflux.app` in `frontend/capacitor.config.json`. For Android packaging after the mobile shell gates pass, run `pnpm --dir frontend exec cap add android` and `pnpm --dir frontend exec cap sync android`.

## Safety boundary

This repository does not promise profitable trading, production readiness, custody, brokerage authorization, legal compliance, or a target return. Live capability remains disabled by design. The control platform, not an agent prompt or generic skills repository, is the system of record for trading safety.
