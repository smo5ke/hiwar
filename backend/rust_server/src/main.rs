mod backend;
mod pilot_gate;
use std::str::FromStr;
use axum::{extract::State, http::StatusCode, response::IntoResponse, routing::get, Json, Router};
use serde::Serialize;
use sqlx::{postgres::{PgConnectOptions, PgPoolOptions, PgSslMode}, PgPool};
use std::{net::{IpAddr, SocketAddr}, time::Duration};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Mode { Local, Staging, PrivateTest, NorthflankPilot, RenderPilot }
impl Mode {
    fn parse(raw: &str) -> Result<Self, &'static str> {
        match raw { "local" => Ok(Self::Local), "staging-foundation" => Ok(Self::Staging), "private-test" => Ok(Self::PrivateTest), "northflank-pilot" => Ok(Self::NorthflankPilot), "render-pilot" => Ok(Self::RenderPilot), _ => Err("unsupported deployment mode") }
    }
    fn label(self) -> &'static str { match self { Self::Local => "rust-foundation", Self::Staging => "rust-staging-foundation", Self::PrivateTest => "rust-private-test", Self::NorthflankPilot => "rust-northflank-pilot", Self::RenderPilot => "rust-render-pilot" } }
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
        Mode::Staging | Mode::PrivateTest | Mode::NorthflankPilot | Mode::RenderPilot => addr == SocketAddr::from(([0, 0, 0, 0], 8080)),
    };
    if !permitted { return Err("bind not permitted in this mode"); }
    Ok(addr)
}
fn valid_secret(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
// Log only constant stage names and coarse error categories, never source errors or secret values.
fn stage<T, E>(name: &'static str, result: Result<T, E>) -> Result<T, E> {
    if result.is_err() { eprintln!("HIWAR startup failed: {name}"); }
    result
}
fn db_stage<T>(name: &'static str, result: Result<T, sqlx::Error>) -> Result<T, sqlx::Error> {
    if let Err(ref error) = result {
        let category = match error {
            sqlx::Error::Database(db) => match db.code().as_deref() {
                Some("28P01" | "28000") => "authentication_failed",
                Some("3D000") => "database_not_found",
                Some("42501") => "permission_denied",
                Some("53300") => "connection_limit",
                Some("57P03") => "database_starting",
                _ => "database_error",
            },
            sqlx::Error::Tls(_) => "tls_verification_failed",
            sqlx::Error::PoolTimedOut => "connection_timeout",
            sqlx::Error::Io(_) => "network_or_io_error",
            _ => "other_database_error",
        };
        eprintln!("HIWAR startup failed: {name} ({category})");
    }
    result
}
// Diagnostics are limited to fixed labels, numeric migration versions and SQLSTATE.
// Do not print the database error message, detail, query, URL or credentials.
fn migration_stage(result: Result<(), sqlx::migrate::MigrateError>) -> Result<(), sqlx::migrate::MigrateError> {
    use sqlx::migrate::MigrateError;
    fn safe_state(error: &sqlx::Error) -> String {
        if let sqlx::Error::Database(db) = error {
            if let Some(code) = db.code() {
                if code.len() == 5 && code.bytes().all(|b| b.is_ascii_uppercase() || b.is_ascii_digit()) {
                    return code.into_owned();
                }
            }
        }
        "unavailable".to_owned()
    }
    if let Err(error) = &result {
        match error {
            MigrateError::ExecuteMigration(cause, version) => eprintln!("HIWAR startup failed: PostgreSQL migrations version={version} SQLSTATE={}", safe_state(cause)),
            MigrateError::Execute(cause) => eprintln!("HIWAR startup failed: PostgreSQL migrations setup SQLSTATE={}", safe_state(cause)),
            MigrateError::VersionMismatch(version) => eprintln!("HIWAR startup failed: PostgreSQL migrations checksum_mismatch version={version}"),
            MigrateError::VersionMissing(version) => eprintln!("HIWAR startup failed: PostgreSQL migrations missing_version={version}"),
            MigrateError::Dirty(version) => eprintln!("HIWAR startup failed: PostgreSQL migrations dirty_version={version}"),
            _ => eprintln!("HIWAR startup failed: PostgreSQL migrations other_error"),
        }
    }
    result
}
fn read_render_file(name: &'static str) -> Result<String, Box<dyn std::error::Error>> {
    let result = std::fs::read_to_string(format!("/etc/secrets/{name}"));
    if let Err(ref error) = result {
        eprintln!("HIWAR startup failed: secret file {name} ({:?})", error.kind());
    }
    Ok(result?)
}
fn render_secret(name: &'static str) -> Result<String, Box<dyn std::error::Error>> {
    let value = read_render_file(name)?;
    let value = value.trim_end_matches(['\r', '\n']);
    if value.is_empty() || value.len() > 8192 || value.chars().any(char::is_control) {
        eprintln!("HIWAR startup failed: secret file {name} has invalid format");
        return Err("invalid Render secret file".into());
    }
    Ok(value.to_owned())
}
#[tokio::main]
async fn main() {
    if run().await.is_err() { eprintln!("HIWAR foundation startup or runtime failed; verify local configuration and database."); std::process::exit(1); }
}
async fn run() -> Result<(), Box<dyn std::error::Error>> {
    let mode = stage("HIWAR_MODE", Mode::parse(&std::env::var("HIWAR_MODE").unwrap_or_else(|_| "local".into())))?;
    eprintln!("HIWAR startup diagnostics v2: mode={}", mode.label());
    let bind = stage("HIWAR_BIND", bind_address(&std::env::var("HIWAR_BIND").unwrap_or_else(|_| "127.0.0.1:8080".into()), mode))?;
    let pilot_gate = if mode == Mode::NorthflankPilot {
        Some(pilot_gate::Gate::from_hex(&std::env::var("HIWAR_PILOT_KEY_SHA256")?)?)
    } else if mode == Mode::RenderPilot {
        Some(stage("hiwar-pilot-digest format (64 lowercase hex characters)", pilot_gate::Gate::from_hex(&render_secret("hiwar-pilot-digest")?))?)
    } else { None };
    let options = PgPoolOptions::new().max_connections(if pilot_gate.is_some() { 3 } else { 5 }).acquire_timeout(Duration::from_secs(5));
    let pool = match mode {
        Mode::Local => {
            let url = std::env::var("DATABASE_URL")?;
            let pool = options.connect(&url).await?;
            sqlx::migrate!("./migrations").run(&pool).await?;
            pool
        }
        Mode::RenderPilot => {
            // Render secret files are mounted at runtime; never accept env overrides.
            let url = render_secret("hiwar-db-url")?;
            let ca = read_render_file("aiven-ca.pem")?;
            if !ca.contains("-----BEGIN CERTIFICATE-----") || !ca.contains("-----END CERTIFICATE-----") {
                eprintln!("HIWAR startup failed: aiven-ca.pem format");
                return Err("invalid CA certificate".into());
            }
            let connect = stage("hiwar-db-url format", PgConnectOptions::from_str(&url))?
                .ssl_mode(PgSslMode::VerifyFull)
                .ssl_root_cert("/etc/secrets/aiven-ca.pem");
            eprintln!("HIWAR startup: connecting to PostgreSQL with verified TLS");
            let pool = db_stage("PostgreSQL connection", options.connect_with(connect).await)?;
            eprintln!("HIWAR startup: PostgreSQL connected");
            let privileged: bool = db_stage("PostgreSQL role check", sqlx::query_scalar("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls FROM pg_roles WHERE rolname = current_user").fetch_one(&pool).await)?;
            if privileged { eprintln!("HIWAR startup failed: PostgreSQL role has elevated privileges"); return Err("pilot database role is privileged".into()); }
            let permitted: bool = db_stage("PostgreSQL schema permission check", sqlx::query_scalar("SELECT has_schema_privilege(current_user, 'public', 'USAGE') AND has_schema_privilege(current_user, 'public', 'CREATE')").fetch_one(&pool).await)?;
            if !permitted { eprintln!("HIWAR startup failed: PostgreSQL public schema USAGE/CREATE missing"); return Err("schema permission missing".into()); }
            eprintln!("HIWAR startup: applying database migrations");
            migration_stage(sqlx::migrate!("./migrations").run(&pool).await)?;
            eprintln!("HIWAR startup: database migrations complete");
            pool
        }
        Mode::NorthflankPilot => {
            // Fresh, dedicated database, non-admin owner only; no plaintext or TLS downgrade.
            let url = std::env::var("DATABASE_URL")?;
            let connect = PgConnectOptions::from_str(&url)?
                .ssl_mode(PgSslMode::VerifyFull)
                .ssl_root_cert("/etc/ssl/certs/ca-certificates.crt");
            let pool = options.connect_with(connect).await?;
            let privileged: bool = sqlx::query_scalar("SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls FROM pg_roles WHERE rolname = current_user").fetch_one(&pool).await?;
            if privileged { return Err("pilot database role is privileged".into()); }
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
        _ => { eprintln!("HIWAR startup failed: HIWAR_LOCAL_BACKEND is incompatible with deployment mode"); return Err("local backend requires local mode".into()); },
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
    if let Some(gate) = pilot_gate {
        // Gate runs BEFORE credential parsing or Argon2 work. Health endpoints reveal no account data.
        let gated = stage("pilot backend initialization", backend::router_with_slots(pool.clone(), 1))?
            .layer(axum::middleware::from_fn_with_state(gate, pilot_gate::authorize));
        app = app.merge(gated);
    }
    let listener = stage("HTTP listener bind", tokio::net::TcpListener::bind(bind).await)?;
    eprintln!("HIWAR startup: HTTP listener ready");
    stage("HTTP server runtime", axum::serve(listener, app).with_graceful_shutdown(shutdown()).await)?;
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
    #[test] fn render_mode_policy() {
        assert_eq!(Mode::parse("render-pilot"), Ok(Mode::RenderPilot));
        assert!(bind_address("0.0.0.0:8080", Mode::RenderPilot).is_ok());
        assert!(bind_address("0.0.0.0:10000", Mode::RenderPilot).is_err());
        assert_eq!(report(Mode::RenderPilot, "ok").mode, "rust-render-pilot");
    }
    #[test] fn secret_policy() {
        assert!(valid_secret(&"a1".repeat(32)));
        assert!(!valid_secret("password"));
        assert!(!valid_secret(&"A".repeat(64)));
    }
}
