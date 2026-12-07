# HIWAR Phase 1.3 — execution report

Implemented and locally exercised an isolated account identity reference service in Python/FastAPI/SQLite, a JVM HTTPS account transport, OpenAPI contract, and Android Compose account preview source on top of the Phase 1.2 verified archive. All previous source and historical test records retained. New credentials never unlock relay or cryptographic devices. No real accounts or production deployment.

## Local validation
- 86 Python unittest cases, including 23 new identity API cases and 63 prior API/layout/architecture cases.
- 19 JVM identity HTTPS checks across two runs (six input-policy checks repeated); real TLS registration, login, profile, list, logout, revoked-token rejection and untrusted certificate rejection.
- 25 prior Kotlin core/HTTP checks.
- 20 prior JVM PIN-envelope checks.
- 32 prior Linux C/OpenSSL lab assertions.
- Total: 182 recorded passing checks/assertions across these suites; not necessarily independent security tests. See `phase13-*-results.txt` and regression logs.

## Decisions and limitations
Account credentials: username plus 15–128 Unicode character password, Argon2id (64 MiB, 3 iterations, p=1), random salts, opaque 256-bit bearer sessions (hashed at rest), 60-minute absolute expiry/15-minute idle expiry, max 10 sessions, 5 auth attempts per name/5 minutes, 120 globally per 5 minutes; max four concurrent hash operations per app. Session IDs are not device IDs. Separate databases and token scopes. Rate limits are local fixed windows and may be abused for denial of service; password screening, account recovery/deletion, password changes, passkeys/MFA and distributed protection remain unimplemented. No server password privacy at login, no proof-of-possession, no production E2EE.

Android account preview opens after vault unlock and uses in-memory-only bearer tokens. Origin disabled by default; HTTPS certificate and hostname validation required; no credential transport through legacy cleartext health endpoint. Leaving screen/locking drops local state, not necessarily server session. No notifications. The Android SDK, Gradle, and Rust toolchain are not available here; Android Compose, Android Keystore, SQLCipher device tests, and Rust/PostgreSQL build/run remain unverified. No APK. No independent audit or sensitive-use approval.

## Acceptance
Local reference and JVM transport: provisional pass. Android and production backend integration: pending. Phase 1.4 must establish device proof-of-possession, authorization and identity verification before bridging account and relay services. Prior build gates must still be fulfilled.
