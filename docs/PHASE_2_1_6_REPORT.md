# HIWAR 2.1.6 — staging hosting foundation

Base: 2.1.5 full archive. Android, cryptographic engines and prior CI workflows are unchanged.

## Delivered
- Rust explicit local/staging modes, health-only capability report, schema-aware readiness and graceful SIGTERM shutdown; four Rust unit tests authored but not executed here.
- Multi-stage Dockerfile, non-root runtime, Caddy TLS 1.3 reverse proxy, private data/upstream networks, PostgreSQL 16 and independent admin/runtime secret files.
- Initial DB provisioning with least-privilege read-only runtime role; no account/message schema or Rust implementation of these APIs yet.
- Secret generation with overwrite protection, private-by-default bind, opt-in public health, Arabic instructions and separate GitHub integration workflow.

## Verified in this environment
19 Python configuration/secret tests passed. Two YAML files parsed, two shell scripts passed Bash syntax checks. Docker and cargo commands failed because executables are absent. No Rust compilation, container startup, actual PostgreSQL permissions, live TLS, real VPS or Android tests performed during this phase. See `phase216-validation.txt`.

## Residual risks and decisions
Single trusted host, unencrypted internal service traffic, file-backed secrets and mutable image tags; no reviewed Cargo.lock or production backup/restore, metrics or service resource sizing. Public access is intentionally health-only; the existing Python/SQLite identity and message service is not deployed. No domain/server provisioned. Existing two-phone acceptance remains open. Do not use for real user data.

## Next gate
Run **HIWAR staging foundation verification** in GitHub. Resolve actual build/runtime issues; verify on a chosen domain if desired. Next engineering stage: port account/session/device and Olm relay contracts to Rust/PostgreSQL with migrations, transactional tests and security gates, then complete two-device testing before public messaging.
