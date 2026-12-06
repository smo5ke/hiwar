# HIWAR | حوار — Phase 0.3 report

Status: local executable transport reference completed and tested. Production acceptance remains blocked; owner review pending.

## Implemented
- Nine HTTP operations (eight paths), generated OpenAPI 3.1 with request/response schemas and bearer security declaration.
- FastAPI local service, SQLite transactional queue, per-device credentials, account-scoped enrollment/revocation, public key directory, bounded opaque envelopes, stable foreground sync, idempotent retries and ACKs, queue/receipt expiry and explicit purge.
- Preserved the phase 0.2 C laboratory and phase 0.1 files; updated current entry points. No FCM, external notifications or background bypass.
- Loopback integration test builds the existing C laboratory as a shared library, generates two test identities in memory, starts the reference HTTP server, encrypts with HPKE Auth, sends the opaque packet, retrieves it, decrypts locally, rejects a modified packet and acknowledges/removes it. Checks that synthetic plaintext is absent from transmitted bytes and the database file. This is not a proof that a malicious client cannot send plaintext or that all memory/disk leakage is absent.

## Actual results
- 39 reference API tests, 1 actual loopback HTTP + C lab test, 8 original architecture tests: 48 passed, no skips.
- Previous crypto lab regression: 32/32 assertions passed, including 100 random roundtrips. No new sanitizer run in this phase.
- Initial test run passed but produced SQLite ResourceWarning notices. Explicit connection closing was added; final run with ResourceWarning enabled as an error passed without those warnings.
- Python 3.13.5, FastAPI 0.128.2, Pydantic 2.13.5, Starlette 0.50.0, HTTPX 0.28.1, Uvicorn 0.48.0, SQLite 3.46.1. These are tested direct versions, not verified release dependencies. Rust compiler/Cargo unavailable on PATH; Android SDK/Gradle not tested. No Android APK built.

## Decisions and unresolved gates
- Local reference uses Python/SQLite to execute contracts in available environment, not a permanent architecture change. Rust/Axum and PostgreSQL remain production targets.
- Proposed defaults: 1 hour bearer expiry, 7 day queue retention, 8 day idempotency receipt retention, 1,000 pending envelopes/device, 48,000 ciphertext bytes and 10 active devices/account. Owner/privacy/load review pending.
- Local testing credentials only; no password/passkey, secure enrollment proof, login renewal, recovery, account deletion, username enumeration protection or anti-abuse rate limiting. Existing active device can mint another device's token. No production authorization assurance.
- Server is opaque relay, not ciphertext verifier. No production key provider, key transparency, authenticated binding of routing fields, persistent client replay/ratchet, device-specific key proof, key rotation or group support. HPKE lab limitations from phase 0.2 persist.
- Loopback HTTP only, no TLS/WSS, push, scheduled purge, load or adversarial fuzz testing. Queue limits can be abused to deny delivery; metadata and SQLite file pages can persist. Receipt IDs are not cryptographic replay defense; no exactly-once delivery guarantee.
- No independent audit, no dependency CVE scan, no full dependency lock/SBOM, no production readiness or legal review. Exact production protocol and library license/Android artifact selection remain blocking gates.

## Next phase
1.1: Android Kotlin/Compose project and Rust/Axum/PostgreSQL skeleton, reproducible toolchain, local development setup, port and rerun contract tests. Do not ship real private messages until production cryptographic provider, authentication and security gates pass.
