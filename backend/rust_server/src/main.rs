mod backend;
use axum::{extract::State, http::StatusCode, response::IntoResponse, routing::get, Json, Router};
use serde::Serialize;
use sqlx::{postgres::{PgConnectOptions, PgPoolOptions, PgSslMode}, PgPool};
use std::{net::{IpAddr, SocketAddr}, time::Duration};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mode { Local, Staging, PrivateTest }
impl Mode {
    fn parse(raw: &str) -> Result<Self, &'static str> {
        match raw { "local" => Ok(Self::Local), "staging-foundation" => Ok(Self::Staging), "private-test" => Ok(Self::PrivateTest), _ => Err("unsupported deployment mode") }
    }
    fn label(self) -> &'static str { match self { Self::Local => "rust-foundation", Self::Staging => "rust-staging-foundation", Self::PrivateTest => "rust-private-test" } }
}
#[derive(Clone)]
struct AppState { pool: PgPool, mode: Mode }
#[derive(Serialize)]
struct Health { status: &'static str, mode: &'static str, messaging_enabled: bool }
fn report(mode: Mode, status: &'static str) -> Health { Health { status, mode: mode.label(), messaging_enabled: false } }
async fn health(State(state): State<AppState>) -> Json<Health> { Json(report(state.mode, "ok")) }
async fn ready(State(state): State<AppState>) -> impl IntoResponse {
    // A connected database without the expected schema is not ready.
    let check = sqlx::query_scalar::<_, i32>("SELECT schema_version FROM public.hiwar_schema_metadata WHERE singleton = true").fetch_one(&state.pool);
    match tokio::time::timeout(Duration::from_secs(2), check).await {
        Ok(Ok(1)) => (StatusCode::OK, Json(report(state.mode, "ok"))),
        _ => (StatusCode::SERVICE_UNAVAILABLE, Json(report(state.mode, "unavailable"))),
    }
}
async fn shutdown() {
    #[cfg(unix)]
    {
        use tokio::signal::unix::{signal, SignalKind};
        match signal(SignalKind::terminate()) {
            Ok(mut sigterm) => { tokio::select! { _ = tokio::signal::ctrl_c() => {}, _ = sigterm.recv() => {} } }
            Err(_) => { let _ = tokio::signal::ctrl_c().await; }
        }
    }
    #[cfg(not(unix))]
    { let _ = tokio::signal::ctrl_c().await; }
}
fn bind_address(raw: &str, mode: Mode) -> Result<SocketAddr, &'static str> {
    let addr: SocketAddr = raw.parse().map_err(|_| "invalid bind address")?;
    if addr.port() == 0 { return Err("invalid port"); }
    let permitted = match mode {
        Mode::Local => addr.ip() == IpAddr::from([127, 0, 0, 1]),
        Mode::Staging | Mode::PrivateTest => addr == SocketAddr::from(([0, 0, 0, 0], 8080)),
    };
    if !permitted { return Err("bind not permitted in this mode"); }
    Ok(addr)
}
fn valid_secret(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
#[tokio::main]
async fn main() {
    if run().await.is_err() { eprintln!("HIWAR foundation startup or runtime failed; verify local configuration and database."); std::process::exit(1); }
}
async fn run() -> Result<(), Box<dyn std::error::Error>> {
    let mode = Mode::parse(&std::env::var("HIWAR_MODE").unwrap_or_else(|_| "local".into()))?;
    let bind = bind_address(&std::env::var("HIWAR_BIND").unwrap_or_else(|_| "127.0.0.1:8080".into()), mode)?;
    let options = PgPoolOptions::new().max_connections(5).acquire_timeout(Duration::from_secs(5));
    let pool = match mode {
        Mode::Local => {
            let url = std::env::var("DATABASE_URL")?;
            let pool = options.connect(&url).await?;
            sqlx::migrate!("./migrations").run(&pool).await?;
            pool
        }
        Mode::Staging | Mode::PrivateTest => {
            // Single-host private Compose network only. No external database or URL override.
            // DB TLS and production migration roles must be added before real user traffic.
            if std::env::var_os("DATABASE_URL").is_some() { return Err("URL override prohibited in staging".into()); }
            let secret = std::fs::read_to_string("/run/secrets/db_runtime_password")?;
            let secret = secret.trim_end_matches('\n');
            if !valid_secret(secret) { return Err("invalid runtime secret".into()); }
            let connect = PgConnectOptions::new().host("db").port(5432).database("hiwar")
                .username("hiwar_runtime").password(secret).ssl_mode(PgSslMode::Disable);
            options.connect_with(connect).await?
        }
    };
    let local_backend = match std::env::var("HIWAR_LOCAL_BACKEND").as_deref() {
        Err(std::env::VarError::NotPresent) | Ok("0") => false,
        Ok("1") if mode == Mode::Local => true,
        _ => return Err("local backend requires local mode".into()),
    };
    let private_backend = mode == Mode::PrivateTest;
    if private_backend {
        // Provisioning must be completed by the separate database administrator.
        let installed: i32 = sqlx::query_scalar("SELECT schema_version FROM public.hiwar_schema_metadata WHERE singleton = true").fetch_one(&pool).await?;
        if installed != 1 { return Err("unexpected foundation schema".into()); }
        let tables: i64 = sqlx::query_scalar("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name IN ('identities','account_sessions','auth_limits','crypto_devices','device_challenges','olm_identities','olm_prekeys','olm_nonces','olm_queue')").fetch_one(&pool).await?;
        if tables != 9 { return Err("private test schema incomplete".into()); }
    }
    let mut app = Router::new().route("/health", get(health)).route("/ready", get(ready)).with_state(AppState { pool: pool.clone(), mode });
    if local_backend { app = app.merge(backend::router(pool.clone())?); }
    if private_backend { app = app.merge(backend::router(pool.clone())?); }
    let listener = tokio::net::TcpListener::bind(bind).await?;
    axum::serve(listener, app).with_graceful_shutdown(shutdown()).await?;
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn local_only() {
        assert!(bind_address("127.0.0.1:8080", Mode::Local).is_ok());
        for bad in ["0.0.0.0:8080", "192.168.1.1:8080", "[::]:8080", "127.0.0.1:0", "invalid"] { assert!(bind_address(bad, Mode::Local).is_err()); }
    }
    #[test] fn staging_bind_is_explicit() {
        assert!(bind_address("0.0.0.0:8080", Mode::Staging).is_ok());
        assert!(bind_address("0.0.0.0:8081", Mode::Staging).is_err());
        assert!(Mode::parse("production").is_err());
    }
    #[test] fn health_labels_foundation() {
        for mode in [Mode::Local, Mode::Staging] { let value = report(mode, "ok"); assert_eq!(value.status, "ok"); assert!(!value.messaging_enabled); }
    }
    #[test] fn private_test_bind_policy() {
        assert_eq!(Mode::parse("private-test"), Ok(Mode::PrivateTest));
        assert!(bind_address("0.0.0.0:8080", Mode::PrivateTest).is_ok());
        assert!(bind_address("0.0.0.0:8081", Mode::PrivateTest).is_err());
        assert!(!report(Mode::PrivateTest, "ok").messaging_enabled);
    }
    #[test] fn secret_policy() {
        assert!(valid_secret(&"a1".repeat(32)));
        assert!(!valid_secret("password"));
        assert!(!valid_secret(&"A".repeat(64)));
    }
}
