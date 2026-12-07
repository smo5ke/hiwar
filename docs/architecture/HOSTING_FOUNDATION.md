# Hosting foundation — 2.1.6

Status: staging scaffold only; runtime gates pending. Never accept user data.

```mermaid
flowchart LR
  U[HTTPS health client] -->|TLS 1.3| C[Caddy edge]
  C -->|GET /health only| A[Rust Axum foundation]
  A -->|private single-host data network| D[(PostgreSQL 16)]
```

- Caddy is the only service with published ports, default loopback. Public health exposure requires explicit setup. No public `/ready`, accounts or message routes. No access logging configured at the edge; default operational logs still need review.
- API runs under UID 10001, read-only root filesystem, no Linux capabilities, no privilege escalation. Caddy has only NET_BIND_SERVICE added after dropping capabilities. PostgreSQL uses the official image's startup model and persistent volume; host administrators remain trusted.
- Data and upstream networks are internal; the edge cannot join the database network. This is a single trusted host configuration, not an isolation boundary against root or compromised Docker. Caddy terminates TLS; edge-to-API and DB transport are not encrypted in this local network. DB passwords use SCRAM; no cross-host use. Production needs a separately reviewed internal transport model.
- Database bootstrap creates schema version 1 using the existing migration SQL on first empty volume, then provisions a read-only runtime role without database/schema creation rights. Rust staging never performs migrations. Later migrations require a versioned, separate privileged migration job; do not modify historical init files to upgrade an existing DB.
- Secrets are independent 256-bit random hex strings generated via Python secrets. Compose mounts secret files; directory mode 0700 with file mode 0444 to permit separate container UIDs to read their own mounted file. This is not a vault, encryption at rest or orchestrator secret store. Local host owner and Docker administrator can read secrets. Reinitialization refuses overwrites; partial setup errors require operator inspection. Rotation not yet implemented.
- TLS keys are persisted in the Caddy volume. Public certificates require valid DNS and ACME reachability. Local smoke uses disposable local CA with strict verification; no trust bypass. No public TLS test has run.
- Rust readiness checks expected schema version and uses a 2-second timeout; liveness does not imply DB readiness. SIGTERM graceful shutdown added. No health status claims messaging capability.
- Mutable image tags and transitive Rust dependencies still require digest pinning, lockfile generation/review, SBOM and vulnerability checks. Backup encryption, tested recovery, access controls, rate limits and monitoring are outstanding.

## Acceptance gate
GitHub workflow builds containers and runs actual TLS, authorization, negative public route and DB outage/recovery tests. Local Python tests verify configuration and secret creation only. Native runtime, public DNS/certificate and two-Android-device acceptance are separate. The previous Python/SQLite reference remains offline-only; do not proxy it or set a production messaging flag.

## Sources
- https://docs.docker.com/compose/how-tos/startup-order/
- https://docs.docker.com/reference/compose-file/services/
- https://caddyserver.com/docs/running
- https://caddyserver.com/docs/caddyfile/directives/reverse_proxy
- https://docs.rs/sqlx/0.8.5/sqlx/postgres/struct.PgConnectOptions.html
