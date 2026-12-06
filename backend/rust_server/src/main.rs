use axum::{extract::State, http::StatusCode, response::IntoResponse, routing::get, Json, Router};
use serde::Serialize;
use sqlx::{postgres::PgPoolOptions, PgPool};
use std::{net::{IpAddr, SocketAddr}, time::Duration};

#[derive(Serialize)]
struct Health { status: &'static str, mode: &'static str }
async fn health() -> Json<Health> { Json(Health { status: "ok", mode: "rust-foundation" }) }
async fn ready(State(pool): State<PgPool>) -> impl IntoResponse {
    match tokio::time::timeout(Duration::from_secs(2), sqlx::query_scalar::<_, i32>("SELECT 1").fetch_one(&pool)).await {
        Ok(Ok(1)) => (StatusCode::OK, Json(Health { status: "ok", mode: "rust-foundation" })),
        _ => (StatusCode::SERVICE_UNAVAILABLE, Json(Health { status: "unavailable", mode: "rust-foundation" })),
    }
}
async fn shutdown() { let _ = tokio::signal::ctrl_c().await; }
fn bind_address(raw: &str) -> Result<SocketAddr, &'static str> {
    let addr: SocketAddr = raw.parse().map_err(|_| "invalid bind address")?;
    if addr.ip() != IpAddr::from([127, 0, 0, 1]) { return Err("foundation must bind to IPv4 loopback"); }
    Ok(addr)
}
#[tokio::main]
async fn main() {
    if run().await.is_err() { eprintln!("HIWAR foundation startup or runtime failed; verify local configuration and database."); std::process::exit(1); }
}
async fn run() -> Result<(), Box<dyn std::error::Error>> {
    let bind = bind_address(&std::env::var("HIWAR_BIND").unwrap_or_else(|_| "127.0.0.1:8080".into()))?;
    let url = std::env::var("DATABASE_URL")?;
    let pool = PgPoolOptions::new().max_connections(5).acquire_timeout(Duration::from_secs(5)).connect(&url).await?;
    sqlx::migrate!("./migrations").run(&pool).await?;
    let app = Router::new().route("/health", get(health)).route("/ready", get(ready)).with_state(pool);
    let listener = tokio::net::TcpListener::bind(bind).await?;
    axum::serve(listener, app).with_graceful_shutdown(shutdown()).await?;
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn local_only() {
        assert!(bind_address("127.0.0.1:8080").is_ok());
        for bad in ["0.0.0.0:8080", "192.168.1.1:8080", "[::]:8080", "invalid"] { assert!(bind_address(bad).is_err()); }
    }
    #[tokio::test] async fn health_labels_foundation() {
        let Json(value) = health().await;
        assert_eq!(value.status, "ok"); assert_eq!(value.mode, "rust-foundation");
    }
}
