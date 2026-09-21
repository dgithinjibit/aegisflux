use axum::{
    extract::State,
    http::{header, HeaderValue, Method, StatusCode},
    routing::{get, post},
    Json, Router,
};
use chrono::{DateTime, Utc};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, env, net::SocketAddr, path::PathBuf, sync::Arc};
use tokio::sync::Mutex;
use tower_http::{cors::CorsLayer, trace::TraceLayer};
use tracing::info;
use uuid::Uuid;

mod state;

#[derive(Clone)]
struct AppState {
    _http: Client,
    true_markets_url: String,
    paper: Arc<Mutex<PaperState>>,
    store: state::JsonStateStore,
    _process_lock: Arc<state::ProcessLock>,
}

#[derive(Debug, Serialize)]
struct ApiError {
    code: &'static str,
    message: String,
    request_id: Uuid,
}
#[derive(Debug, Serialize, Deserialize)]
struct PricePoint {
    symbol: String,
    price: f64,
    change_24h: f64,
    volume_24h: f64,
    as_of: DateTime<Utc>,
}
#[derive(Debug, Serialize, Deserialize)]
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

#[derive(Debug, Default, Clone, Serialize, Deserialize)]
struct PaperState {
    kill_active: bool,
    kill_reason: Option<String>,
    positions: HashMap<String, f64>,
    idempotency: HashMap<String, PaperExecutionResponse>,
    sequence: u64,
    recovery_status: String,
}
#[derive(Debug, Deserialize, Serialize)]
struct PaperIntentRequest {
    decision_id: Uuid,
    instrument: String,
    target_position: f64,
    current_position: f64,
    reference_price: f64,
    deadline: String,
    idempotency_key: String,
    data_fresh: bool,
    data_quality: String,
    disagreement: f64,
    max_disagreement: f64,
    working_order_count: u32,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
struct PaperExecutionResponse {
    environment: String,
    client_order_id: Uuid,
    decision_id: Uuid,
    idempotency_key: String,
    instrument: String,
    status: String,
    filled_delta: f64,
    filled_position: f64,
    fill_price: f64,
    reason_code: String,
    risk_status: String,
}
#[derive(Debug, Serialize)]
struct AgentStatus {
    environment: &'static str,
    state: &'static str,
    live_enabled: bool,
    execution_mode: &'static str,
    kill_active: bool,
    kill_reason: Option<String>,
    recovery_status: String,
    capabilities: Vec<&'static str>,
}
#[derive(Debug, Deserialize)]
struct PaperKillRequest {
    reason: String,
    authorized_by: String,
}
#[derive(Debug, Serialize)]
struct PaperKillResponse {
    environment: &'static str,
    state: &'static str,
    kill_active: bool,
    reason: String,
    authorized_by: String,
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

async fn agent_status(State(state): State<Arc<AppState>>) -> Json<AgentStatus> {
    let paper = state.paper.lock().await;
    Json(AgentStatus {
        environment: "paper",
        state: if paper.kill_active {
            "blocked"
        } else {
            "ready"
        },
        live_enabled: false,
        execution_mode: "server-owned-paper-only",
        kill_active: paper.kill_active,
        kill_reason: paper.kill_reason.clone(),
        recovery_status: paper.recovery_status.clone(),
        capabilities: vec![
            "read_public_market_data",
            "accept_typed_paper_intent",
            "execute_paper_fill",
            "record_idempotency",
        ],
    })
}

async fn paper_intent(
    State(state): State<Arc<AppState>>,
    Json(req): Json<PaperIntentRequest>,
) -> Result<Json<PaperExecutionResponse>, (StatusCode, Json<ApiError>)> {
    let instrument = req.instrument.trim().to_uppercase();
    if !["BTC-USD", "ETH-USD", "SOL-USD"].contains(&instrument.as_str()) {
        return Err(client_error(
            "INVALID_INSTRUMENT",
            "Paper API supports BTC-USD, ETH-USD, and SOL-USD",
        ));
    }
    if req.idempotency_key.trim().is_empty() || req.idempotency_key.len() > 128 {
        return Err(client_error(
            "INVALID_IDEMPOTENCY_KEY",
            "A bounded non-empty idempotency key is required",
        ));
    }
    if !req.target_position.is_finite()
        || !req.current_position.is_finite()
        || !req.reference_price.is_finite()
        || req.reference_price <= 0.0
        || req.target_position.abs() > 1.0
        || (req.target_position.abs() * req.reference_price) > 100_000.0
        || req.deadline.trim().is_empty()
        || !req.data_fresh
        || req.data_quality != "accepted"
        || !req.disagreement.is_finite()
        || !req.max_disagreement.is_finite()
        || req.disagreement < 0.0
        || req.disagreement > req.max_disagreement
        || req.working_order_count > 0
    {
        return Err(client_error(
            "RISK_BLOCKED",
            "Rust risk authority blocked stale, low-quality, disagreeing, oversized, or working-order paper intent",
        ));
    }
    let mut paper = state.paper.lock().await;
    if paper.kill_active {
        return Err((
            StatusCode::CONFLICT,
            Json(ApiError {
                code: "KILL_PLANE_ACTIVE",
                message: paper
                    .kill_reason
                    .clone()
                    .unwrap_or_else(|| "Paper execution is stopped".to_string()),
                request_id: Uuid::new_v4(),
            }),
        ));
    }
    if let Some(existing) = paper.idempotency.get(&req.idempotency_key) {
        return Ok(Json(existing.clone()));
    }
    if let Some(existing_position) = paper.positions.get(&instrument) {
        if (existing_position - req.current_position).abs() > 0.0000001 {
            return Err(client_error(
                "PAPER_STATE_MISMATCH",
                "Submitted current position does not match server-owned paper state",
            ));
        }
    }
    let delta = req.target_position - req.current_position;
    let result = PaperExecutionResponse {
        environment: "paper".into(),
        client_order_id: Uuid::new_v4(),
        decision_id: req.decision_id,
        idempotency_key: req.idempotency_key.clone(),
        instrument: instrument.clone(),
        status: if delta.abs() < 0.0000001 {
            "no_change".into()
        } else {
            "filled".into()
        },
        filled_delta: delta,
        filled_position: req.target_position,
        fill_price: req.reference_price,
        reason_code: "PAPER_FILL".into(),
        risk_status: "approved".into(),
    };
    paper.positions.insert(instrument, req.target_position);
    paper.sequence += 1;
    paper.recovery_status = "healthy".into();
    paper
        .idempotency
        .insert(req.idempotency_key, result.clone());
    state
        .store
        .persist(&*paper)
        .map_err(|error| gateway_error("STATE_PERSIST_FAILED", error.to_string()))?;
    Ok(Json(result))
}

async fn paper_kill(
    State(state): State<Arc<AppState>>,
    Json(req): Json<PaperKillRequest>,
) -> Result<Json<PaperKillResponse>, (StatusCode, Json<ApiError>)> {
    if req.reason.trim().is_empty() || req.authorized_by.trim().is_empty() {
        return Err(client_error(
            "KILL_AUTHORIZATION_REQUIRED",
            "A reason and operator identity are required",
        ));
    }
    let mut paper = state.paper.lock().await;
    paper.kill_active = true;
    paper.kill_reason = Some(req.reason.clone());
    Ok(Json(PaperKillResponse {
        environment: "paper",
        state: "blocked",
        kill_active: true,
        reason: req.reason,
        authorized_by: req.authorized_by,
    }))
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
    Err((StatusCode::NOT_IMPLEMENTED, Json(ApiError { code: "EXECUTION_DISABLED", message: "Authenticated venue execution is disabled. Use the server-owned paper API until testnet gates pass.".into(), request_id: Uuid::new_v4() })))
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
fn client_error(code: &'static str, message: &'static str) -> (StatusCode, Json<ApiError>) {
    (
        StatusCode::BAD_REQUEST,
        Json(ApiError {
            code,
            message: message.into(),
            request_id: Uuid::new_v4(),
        }),
    )
}

fn build_app(state: Arc<AppState>, origin: HeaderValue) -> Router {
    let cors = CorsLayer::new()
        .allow_origin(origin)
        .allow_methods([Method::GET, Method::POST])
        .allow_headers([header::CONTENT_TYPE, header::AUTHORIZATION]);
    Router::new()
        .route("/health", get(|| async { "ok" }))
        .route("/api/v1/market/prices", get(prices))
        .route("/api/v1/agent/status", get(agent_status))
        .route("/api/v1/paper/intent", post(paper_intent))
        .route("/api/v1/paper/kill", post(paper_kill))
        .route("/api/v1/trade/execute", post(execute_trade))
        .with_state(state)
        .layer(cors)
        .layer(TraceLayer::new_for_http())
}

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(env::var("RUST_LOG").unwrap_or_else(|_| "info".into()))
        .init();
    let store = state::JsonStateStore::new(PathBuf::from(
        env::var("AEGISFLUX_PAPER_STATE_PATH")
            .unwrap_or_else(|_| "data/runtime/paper-state.json".into()),
    ));
    let process_lock = Arc::new(
        store
            .acquire()
            .expect("another AegisFlux gateway owns the paper state lock"),
    );
    let mut recovered = store
        .load::<PaperState>()
        .expect("paper state is corrupt; refusing to start");
    if recovered.recovery_status.is_empty() {
        recovered.recovery_status = "fresh".into();
    } else {
        recovered.recovery_status = "recovered".into();
    }
    let state = Arc::new(AppState {
        _http: Client::new(),
        true_markets_url: env::var("TRUE_MARKETS_MARKET_DATA_URL")
            .unwrap_or_else(|_| "https://api.truemarkets.co".into()),
        paper: Arc::new(Mutex::new(recovered)),
        store,
        _process_lock: process_lock,
    });
    info!(target: "aegisflux", upstream = %state.true_markets_url, "gateway starting");
    let origin = env::var("ALLOWED_ORIGIN")
        .unwrap_or_else(|_| "http://localhost:3000".into())
        .parse::<HeaderValue>()
        .expect("ALLOWED_ORIGIN must be a valid origin");
    let app = build_app(state, origin);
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

    fn test_state() -> Arc<AppState> {
        test_state_with_url("https://example.test".into())
    }

    fn test_state_with_url(true_markets_url: String) -> Arc<AppState> {
        let store = state::JsonStateStore::new(
            std::env::temp_dir().join(format!("aegisflux-test-{}.json", Uuid::new_v4())),
        );
        let process_lock = Arc::new(store.acquire().unwrap());
        Arc::new(AppState {
            _http: Client::new(),
            true_markets_url,
            paper: Arc::new(Mutex::new(PaperState::default())),
            store,
            _process_lock: process_lock,
        })
    }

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

    #[tokio::test]
    async fn paper_intent_is_server_owned_and_idempotent() {
        let state = test_state();
        let request = PaperIntentRequest {
            decision_id: Uuid::new_v4(),
            instrument: "BTC-USD".into(),
            target_position: 0.2,
            current_position: 0.0,
            reference_price: 100.0,
            deadline: "2026-09-21T08:00:00Z".into(),
            idempotency_key: "decision-1".into(),
            data_fresh: true,
            data_quality: "accepted".into(),
            disagreement: 0.1,
            max_disagreement: 0.5,
            working_order_count: 0,
        };
        let first = paper_intent(State(state.clone()), Json(request))
            .await
            .unwrap()
            .0;
        let second = paper_intent(
            State(state),
            Json(PaperIntentRequest {
                decision_id: first.decision_id,
                instrument: "BTC-USD".into(),
                target_position: 0.2,
                current_position: 0.0,
                reference_price: 100.0,
                deadline: "2026-09-21T08:00:00Z".into(),
                idempotency_key: "decision-1".into(),
                data_fresh: true,
                data_quality: "accepted".into(),
                disagreement: 0.1,
                max_disagreement: 0.5,
                working_order_count: 0,
            }),
        )
        .await
        .unwrap()
        .0;
        assert_eq!(first.client_order_id, second.client_order_id);
        assert_eq!(first.status, "filled");
    }

    #[tokio::test]
    async fn kill_blocks_paper_intents() {
        let state = test_state();
        let _ = paper_kill(
            State(state.clone()),
            Json(PaperKillRequest {
                reason: "test stop".into(),
                authorized_by: "test".into(),
            }),
        )
        .await
        .unwrap();
        let response = paper_intent(
            State(state),
            Json(PaperIntentRequest {
                decision_id: Uuid::new_v4(),
                instrument: "BTC-USD".into(),
                target_position: 0.2,
                current_position: 0.0,
                reference_price: 100.0,
                deadline: "2026-09-21T08:00:00Z".into(),
                idempotency_key: "decision-2".into(),
                data_fresh: true,
                data_quality: "accepted".into(),
                disagreement: 0.1,
                max_disagreement: 0.5,
                working_order_count: 0,
            }),
        )
        .await;
        assert!(response.is_err());
    }

    #[tokio::test]
    async fn simulated_true_markets_feed_flows_through_rust_gateway_and_risk() {
        use serde_json::json;
        let upstream = Router::new().route("/v1/defi/market/prices", get(|| async {
            Json(json!({"symbol":"BTC","candles":[{"interval":"24h","openPrice":"100","closePrice":"101"}]}))
        }));
        let upstream_listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let upstream_addr = upstream_listener.local_addr().unwrap();
        tokio::spawn(async move {
            axum::serve(upstream_listener, upstream).await.unwrap();
        });
        let state = test_state_with_url(format!("http://{}", upstream_addr));
        let gateway_listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let gateway_addr = gateway_listener.local_addr().unwrap();
        tokio::spawn(async move {
            axum::serve(
                gateway_listener,
                build_app(state, HeaderValue::from_static("http://localhost:3000")),
            )
            .await
            .unwrap();
        });
        let client = reqwest::Client::new();
        let prices_response = client
            .get(format!("http://{}/api/v1/market/prices", gateway_addr))
            .send()
            .await
            .unwrap();
        assert_eq!(prices_response.status(), StatusCode::OK);
        let prices: PricesResponse = prices_response.json().await.unwrap();
        assert_eq!(prices.source, "true-markets-public-rest");
        assert_eq!(prices.prices.len(), 3);
        assert_eq!(prices.prices[0].price, 101.0);
        let execution_response = client
            .post(format!("http://{}/api/v1/paper/intent", gateway_addr))
            .json(&PaperIntentRequest {
                decision_id: Uuid::new_v4(),
                instrument: "BTC-USD".into(),
                target_position: 0.2,
                current_position: 0.0,
                reference_price: prices.prices[0].price,
                deadline: "2026-09-21T08:00:00Z".into(),
                idempotency_key: "e2e-1".into(),
                data_fresh: true,
                data_quality: "accepted".into(),
                disagreement: 0.1,
                max_disagreement: 0.5,
                working_order_count: 0,
            })
            .send()
            .await
            .unwrap();
        assert_eq!(execution_response.status(), StatusCode::OK);
        let execution: PaperExecutionResponse = execution_response.json().await.unwrap();
        assert_eq!(execution.risk_status, "approved");
        assert_eq!(execution.filled_position, 0.2);
    }
}
