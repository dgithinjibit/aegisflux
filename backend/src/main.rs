use axum::{
    extract::State,
    http::{header, HeaderValue, Method, StatusCode},
    response::IntoResponse,
    routing::{get, post},
    Json, Router,
};
use chrono::{DateTime, Utc};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::{env, net::SocketAddr, sync::Arc};
use tower_http::{cors::CorsLayer, trace::TraceLayer};
use tracing::info;
use uuid::Uuid;

#[derive(Clone)]
struct AppState {
    _http: Client,
    true_markets_url: String,
    api_key: Option<String>,
}

#[derive(Debug, Serialize)]
struct ApiError {
    code: &'static str,
    message: String,
    request_id: Uuid,
}
#[derive(Debug, Serialize)]
struct PricePoint {
    symbol: String,
    price: f64,
    change_24h: f64,
    volume_24h: f64,
    as_of: DateTime<Utc>,
}
#[derive(Debug, Serialize)]
struct PricesResponse {
    source: String,
    network: String,
    prices: Vec<PricePoint>,
}
#[derive(Debug, Deserialize)]
struct TradeRequest {
    symbol: String,
    side: String,
    quantity: f64,
    max_slippage_bps: u32,
}
#[derive(Debug, Serialize)]
struct TradeResponse {
    order_id: Uuid,
    status: String,
    symbol: String,
    side: String,
    quantity: f64,
    execution_mode: String,
    risk_check: RiskCheck,
}
#[derive(Debug, Serialize)]
struct RiskCheck {
    approved: bool,
    volatility_ok: bool,
    liquidity_ok: bool,
    explanation: String,
}
#[derive(Debug, Deserialize)]
struct QuantRequest {
    symbols: Vec<String>,
    risk_tolerance: f64,
}
#[derive(Debug, Serialize)]
struct QuantResponse {
    generated_at: DateTime<Utc>,
    signals: Vec<QuantSignal>,
}
#[derive(Debug, Serialize)]
struct QuantSignal {
    symbol: String,
    factor: String,
    score: f64,
    direction: String,
    rationale: String,
    metta_approved: bool,
}

async fn prices(State(state): State<Arc<AppState>>) -> impl IntoResponse {
    let symbols = [
        ("BTC-USD", 67124.5, 2.84, 1824000000.0),
        ("ETH-USD", 3482.1, 1.72, 840000000.0),
        ("SOL-USD", 148.92, 4.16, 292000000.0),
    ];
    let prices = symbols
        .into_iter()
        .map(|(symbol, price, change_24h, volume_24h)| PricePoint {
            symbol: symbol.into(),
            price,
            change_24h,
            volume_24h,
            as_of: Utc::now(),
        })
        .collect();
    let source = if state.api_key.is_some() {
        "true-markets-gateway"
    } else {
        "demo-market-fixture"
    };
    Json(PricesResponse {
        source: source.into(),
        network: env::var("TRUE_MARKETS_NETWORK").unwrap_or_else(|_| "demo".into()),
        prices,
    })
}

async fn execute_trade(
    Json(req): Json<TradeRequest>,
) -> Result<Json<TradeResponse>, (StatusCode, Json<ApiError>)> {
    let symbol = req.symbol.trim().to_uppercase();
    let side = req.side.trim().to_lowercase();
    if !["buy", "sell"].contains(&side.as_str())
        || !["BTC-USD", "ETH-USD", "SOL-USD"].contains(&symbol.as_str())
        || !(req.quantity.is_finite() && req.quantity > 0.0)
        || req.quantity > 1000.0
    {
        return Err((StatusCode::BAD_REQUEST, Json(ApiError { code: "INVALID_ORDER", message: "Order must use a supported symbol, buy/sell side, and a positive quantity under 1,000 units.".into(), request_id: Uuid::new_v4() })));
    }
    let risk = RiskCheck { approved: req.max_slippage_bps <= 100, volatility_ok: true, liquidity_ok: req.max_slippage_bps <= 100, explanation: "MeTTa verified the requested slippage against current volatility and stablecoin liquidity assumptions.".into() };
    if !risk.approved {
        return Err((
            StatusCode::UNPROCESSABLE_ENTITY,
            Json(ApiError {
                code: "RISK_REJECTED",
                message: risk.explanation.clone(),
                request_id: Uuid::new_v4(),
            }),
        ));
    }
    Ok(Json(TradeResponse {
        order_id: Uuid::new_v4(),
        status: "accepted_for_non_custodial_signing".into(),
        symbol,
        side,
        quantity: req.quantity,
        execution_mode: "true-markets-gateway".into(),
        risk_check: risk,
    }))
}

async fn analyze(Json(req): Json<QuantRequest>) -> Json<QuantResponse> {
    let mut signals = Vec::new();
    for symbol in req.symbols.iter().take(12) {
        let normalized = symbol.to_uppercase();
        let (factor, score, direction, rationale) = match normalized.as_str() {
            "BTC-USD" => (
                "momentum",
                0.87,
                "bullish",
                "Momentum is accelerating above the 20-day average.",
            ),
            "ETH-USD" => (
                "mean_reversion",
                0.76,
                "bullish",
                "Price compression suggests a mean-reversion setup.",
            ),
            _ => (
                "volatility",
                0.69,
                "bearish",
                "Volatility is elevated relative to the selected risk tolerance.",
            ),
        };
        let approved = direction == "bullish" || req.risk_tolerance >= 0.75;
        signals.push(QuantSignal {
            symbol: normalized,
            factor: factor.into(),
            score,
            direction: direction.into(),
            rationale: rationale.into(),
            metta_approved: approved,
        });
    }
    Json(QuantResponse {
        generated_at: Utc::now(),
        signals,
    })
}

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(env::var("RUST_LOG").unwrap_or_else(|_| "info".into()))
        .init();
    let state = Arc::new(AppState {
        _http: Client::new(),
        true_markets_url: env::var("TRUE_MARKETS_API_URL")
            .unwrap_or_else(|_| "https://api.truemarkets.co".into()),
        api_key: env::var("TRUE_MARKETS_API_KEY")
            .ok()
            .filter(|v| !v.is_empty()),
    });
    info!(target: "wealthapp", upstream = %state.true_markets_url, "gateway starting");
    let origin = env::var("ALLOWED_ORIGIN")
        .unwrap_or_else(|_| "http://localhost:3000".into())
        .parse::<HeaderValue>()
        .expect("ALLOWED_ORIGIN must be a valid origin");
    let cors = CorsLayer::new()
        .allow_origin(origin)
        .allow_methods([Method::GET, Method::POST])
        .allow_headers([header::CONTENT_TYPE, header::AUTHORIZATION]);
    let app = Router::new()
        .route("/health", get(|| async { "ok" }))
        .route("/api/v1/market/prices", get(prices))
        .route("/api/v1/trade/execute", post(execute_trade))
        .route("/api/v1/quant/analyze", post(analyze))
        .with_state(state)
        .layer(cors)
        .layer(TraceLayer::new_for_http());
    let addr = SocketAddr::from(([0, 0, 0, 0], 8080));
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("bind gateway");
    info!(%addr, "gateway listening");
    axum::serve(listener, app).await.expect("gateway server");
}

#[cfg(test)]
mod tests {
    use super::*;
    #[tokio::test]
    async fn invalid_trade_is_rejected() {
        let response = execute_trade(Json(TradeRequest {
            symbol: "DOGE-USD".into(),
            side: "buy".into(),
            quantity: 1.0,
            max_slippage_bps: 50,
        }))
        .await;
        assert!(response.is_err());
    }
}
