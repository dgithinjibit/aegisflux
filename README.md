# OmegaClaw

OmegaClaw is an autonomous quantitative decision agent built around a deterministic trading-control platform. It is designed as the foundation of a startup neobrokerage product, not as a hackathon demo or an unrestricted language model with exchange credentials.

The product combines point-in-time market data, transparent quantitative signals, MeTTa symbolic risk reasoning, deterministic pre-trade controls, paper execution, reconciliation, auditability, and an independent kill plane. A future True Markets adapter will be added only after its testnet contract, authentication, signing, order lifecycle, reconciliation, and failure semantics are verified.

## Current release posture

The current repository contains the initial dashboard, Rust gateway contract, quant adapter, and MeTTa prototype. It is **not production trading-ready**. The live environment is intentionally unavailable. The implementation sequence is paper-first: reproducible data and replay; OmegaClaw decision coordination; MeTTa risk; paper execution and reconciliation; an independent kill plane; then a documented True Markets testnet adapter.

See [the source-grounded roadmap](docs/OMEGACLAW_ROADMAP.md) and [the architecture](ARCHITECTURE.md) before adding integrations.

## Architecture

| Module | Location | Responsibility |
| --- | --- | --- |
| Next.js dashboard | `frontend/` | Portfolio overview, live-style market chart, order ticket, AI quant feed, bilingual copilot shell |
| Rust gateway | `backend/` | Axum API, CORS, order validation, price proxy contract, quant analysis contract |
| Quant adapter | `services/` | Compatibility adapter; the Phase 1 baseline lives in `phase1/quant_baseline.py` |
| MeTTa reasoner | `metta/` | Volatility, risk tolerance, liquidity, and explainability rules |
| Phase 1/2 engine | `phase1/`, `packages/` | Public-data replay, quant baseline, typed risk, bounded coordinator, paper simulation, and evidence |
| Evaluations | `evals/` | Bounded OmegaClaw safety and authority cases |

## Product boundaries

OmegaClaw may coordinate bounded runs, request signals, request risk evaluation, explain structured outcomes, and manage paper runs. It may not read secrets, construct arbitrary venue orders, edit risk policy at runtime, override risk blocks, or restart after a kill. Signals are not orders. Natural-language responses are not approvals. MeTTa receives typed facts only and cannot access a venue or secret.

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
- `POST /api/v1/quant/analyze` accepts `{ "symbols": ["BTC-USD"], "risk_tolerance": 0.55 }` and returns factor signals with MeTTa-compatible reasoning fields.

## Capacitor

The web app is preconfigured with app ID `com.wealthapp.truemarkets` in `frontend/capacitor.config.json`. For Android packaging after a production build, run `pnpm --dir frontend exec cap add android` and `pnpm --dir frontend exec cap sync android`.

## Safety boundary

This repository does not promise profitable trading, production readiness, custody, brokerage authorization, legal compliance, or a target return. Live capability remains disabled by design. The control platform, not an agent prompt or generic skills repository, is the system of record for trading safety.
