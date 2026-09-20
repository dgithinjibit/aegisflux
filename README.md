# WealthApp — True Markets Quant Advisor

WealthApp is a mobile-first, dark-mode neobrokerage dashboard for the **Call for Builders: Build the Next Wealth App** hackathon. It combines WorldQuant-style factor signals, explainable MeTTa risk rules, and a Rust gateway for non-custodial True Markets execution.

## Architecture

| Module | Location | Responsibility |
| --- | --- | --- |
| Next.js dashboard | `frontend/` | Portfolio overview, live-style market chart, order ticket, AI quant feed, bilingual copilot shell |
| Rust gateway | `backend/` | Axum API, CORS, order validation, price proxy contract, quant analysis contract |
| Quant adapter | `services/` | Deterministic demo factors with a seam for licensed WorldQuant Brain credentials |
| MeTTa reasoner | `metta/` | Volatility, risk tolerance, liquidity, and explainability rules |

## Local execution

1. Install Node.js 20+, pnpm, Rust stable, and Python 3.11+.
2. Copy `.env.example` to `.env` and replace the True Markets credentials when available. Demo mode works without them.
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

## API contract

- `GET /api/v1/market/prices` returns normalized market prices. In local mode it uses deterministic fixtures; with `TRUE_MARKETS_API_KEY` it is ready for the upstream adapter.
- `POST /api/v1/trade/execute` accepts `{ "symbol": "BTC-USD", "side": "buy", "quantity": 0.25, "max_slippage_bps": 50 }` and applies validation plus risk guardrails before dispatch.
- `POST /api/v1/quant/analyze` accepts `{ "symbols": ["BTC-USD"], "risk_tolerance": 0.55 }` and returns factor signals with MeTTa-compatible reasoning fields.

## Capacitor

The web app is preconfigured with app ID `com.wealthapp.truemarkets` in `frontend/capacitor.config.json`. For Android packaging after a production build, run `pnpm --dir frontend exec cap add android` and `pnpm --dir frontend exec cap sync android`.

## Safety boundary

This repository defaults to demo fixtures and does not custody funds or store private keys. A production True Markets adapter must add authenticated request signing, nonce management, idempotency keys, audit logging, secret storage, and an explicit user confirmation step before any live order is dispatched.
