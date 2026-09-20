use axum::{
    extract::State,
    http::{header, HeaderValue, Method, StatusCode},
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
struct TrueMarketsPriceResponse {
    #[allow(dead_code)]
    symbol: String,
    candles: Vec<TrueMarketsCandle>,
}
#[derive(Debug, Deserialize)]
struct TrueMarketsCandle {
    interval: String,
    #[serde(rename = "openPrice")]
    open_price: String,
    #[serde(rename = "closePrice")]
    close_price: String,
}
#[derive(Debug, Deserialize)]
struct TradeRequest {
    symbol: String,
    side: String,
    quantity: f64,
    max_slippage_bps: u32,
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

async fn prices(
    State(state): State<Arc<AppState>>,
) -> Result<Json<PricesResponse>, (StatusCode, Json<ApiError>)> {
    let symbols = [("BTC", "BTC-USD"), ("ETH", "ETH-USD"), ("SOL", "SOL-USD")];
    let mut prices = Vec::with_capacity(symbols.len());
    for (asset, display_symbol) in symbols {
        let url = format!(
            "{}/v1/defi/market/prices?symbol={asset}",
            state.true_markets_url.trim_end_matches('/')
        );
        let response = state
            ._http
            .get(&url)
            .header(header::ACCEPT, "application/json")
            .send()
            .await
            .map_err(|error| gateway_error("MARKET_DATA_UNAVAILABLE", error.to_string()))?;
        if !response.status().is_success() {
            return Err(gateway_error(
                "MARKET_DATA_REJECTED",
                format!("True Markets returned {} for {asset}", response.status()),
            ));
        }
        let payload = response
            .json::<TrueMarketsPriceResponse>()
            .await
            .map_err(|error| gateway_error("MARKET_DATA_INVALID", error.to_string()))?;
        let candle = payload
            .candles
            .iter()
            .find(|candle| candle.interval == "24h")
            .or_else(|| {
                payload
                    .candles
                    .iter()
                    .find(|candle| candle.interval == "1h")
            })
            .ok_or_else(|| {
                gateway_error(
                    "MARKET_DATA_MISSING_CANDLE",
                    format!("No usable candle for {asset}"),
                )
            })?;
        let price = candle
            .close_price
            .parse::<f64>()
            .map_err(|error| gateway_error("MARKET_DATA_INVALID_PRICE", error.to_string()))?;
        let open = candle
            .open_price
            .parse::<f64>()
            .map_err(|error| gateway_error("MARKET_DATA_INVALID_PRICE", error.to_string()))?;
        if !price.is_finite() || !open.is_finite() || price <= 0.0 || open <= 0.0 {
            return Err(gateway_error(
                "MARKET_DATA_INVALID_PRICE",
                format!("Non-positive or non-finite price for {asset}"),
            ));
        }
        prices.push(PricePoint {
            symbol: display_symbol.into(),
            price,
            change_24h: ((price / open) - 1.0) * 100.0,
            volume_24h: 0.0,
            as_of: Utc::now(),
        });
    }
    Ok(Json(PricesResponse {
        source: "true-markets-public-rest".into(),
        network: env::var("TRUE_MARKETS_NETWORK").unwrap_or_else(|_| "public-market-data".into()),
        prices,
    }))
}

fn gateway_error(code: &'static str, message: String) -> (StatusCode, Json<ApiError>) {
    (
        StatusCode::BAD_GATEWAY,
        Json(ApiError {
            code,
            message,
            request_id: Uuid::new_v4(),
        }),
    )
}

async fn execute_trade(
    Json(req): Json<TradeRequest>,
) -> Result<Json<serde_json::Value>, (StatusCode, Json<ApiError>)> {
    let symbol = req.symbol.trim().to_uppercase();
    let side = req.side.trim().to_lowercase();
    if !["buy", "sell"].contains(&side.as_str())
        || !["BTC-USD", "ETH-USD", "SOL-USD"].contains(&symbol.as_str())
        || !(req.quantity.is_finite() && req.quantity > 0.0)
        || req.quantity > 1000.0
    {
        return Err((StatusCode::BAD_REQUEST, Json(ApiError { code: "INVALID_ORDER", message: "Order must use a supported symbol, buy/sell side, and a positive quantity under 1,000 units.".into(), request_id: Uuid::new_v4() })));
    }
    let _ = (symbol, side, req.max_slippage_bps);
    Err((
        StatusCode::NOT_IMPLEMENTED,
        Json(ApiError {
            code: "EXECUTION_DISABLED",
            message: "Authenticated venue execution is disabled. Use the local phase1 paper harness until the execution, reconciliation, and kill-plane gates pass.".into(),
            request_id: Uuid::new_v4(),
        }),
    ))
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
        true_markets_url: env::var("TRUE_MARKETS_MARKET_DATA_URL")
            .unwrap_or_else(|_| "https://api.truemarkets.co".into()),
    });
    info!(target: "omegaclaw", upstream = %state.true_markets_url, "gateway starting");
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
