# Dependency evaluation (desk review only)

| Candidate | Role | Evidence / unresolved issue | Decision |
|---|---|---|---|
| libsignal | Individual E2EE | Signal maintains protocol implementation; AGPLv3; external use unsupported; exact Android APIs, audits and ratchet features not verified | Spike only; licensing gate |
| OpenMLS (candidate) | MLS groups | RFC 9420 target; Android bindings, release compatibility, license and audit scope need verification | Deferred spike |
| SQLCipher for Android | Local DB | Official community/commercial offerings; exact artifact license and ABI compatibility to confirm | Spike only |
| Android Keystore | Wrapping/secure local keys | Platform API; hardware levels vary by device | Proposed platform dependency |
| Argon2id library | Recovery KDF | Requires a maintained library and parameter benchmarks; recovery not MVP | Deferred |
| WebRTC | Calls | Transport/media E2EE topology and group call design require review | Deferred |
| Rust/Axum/Tokio/PostgreSQL | Backend | Exact versions, licenses and dependency SBOM pending build environment | Proposed stack |

Protocol specs are not interchangeable with libraries. No claim that a candidate implements every desired security property. Exact versions and audit findings must be recorded in 0.2 or feature-specific gates. No cryptographic dependency is approved for production.

References: https://github.com/signalapp/libsignal ; https://www.zetetic.net/sqlcipher/license/ ; https://developer.android.com/privacy-and-security/keystore ; https://www.rfc-editor.org/info/rfc9420/

## Phase 0.2 update
OpenSSL HPKE Auth and separate ML-KEM-768 EVP operations were exercised on Linux with OpenSSL runtime 3.5.5 (pkg-config development version 3.5.7). Apache-2.0; source-only lab; no Android ABI or production audit. HPKE is not the production messaging candidate and cannot substitute for the Signal ratchet. See [phase report](PHASE_0_2_REPORT.md). Exact production libsignal and MLS provider selections remain open.
