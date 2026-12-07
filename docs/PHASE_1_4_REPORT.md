# HIWAR Phase 1.4 — Device signing identity and authorization

Status: local reference implemented and tested; Android integration source not built. This is not production-ready and no APK is supplied. Source starts from verified Phase 1.3 archive, retains legacy relay, identity API, crypto lab and local encrypted vault. Added device challenge endpoints, canonical signing transcript, Android hardware-signing adapter, Compose registry/QR/verification UI, SQLCipher contact pins, tests and revised OpenAPI.

## Validation
See `phase14-python-results.txt`, `phase14-device-results.txt`, `phase14-kotlin-results.txt`, `phase14-crypto-results.txt`, `phase14-pin-results.txt`, `phase14-core-results.txt` and `phase14-tls-results.txt` for executed results. The dedicated 24 device tests are a subset of the full Python suite, not additive. JVM checks use ordinary software JCA keys; cross-language checks verify the Python transcript and signature. Android instrumented hardware-signing test added, not run. No Android SDK/Gradle/Rust toolchain in current environment. No independent security audit.

## Outstanding gates
First-device account takeover, absent recovery/attestation, server directory substitution, device approval UX and contact pin lifecycle, storage migration/device tests, abuse/rate limiting beyond prototype limits, production authentication and Rust/PostgreSQL port remain open. Signatures are not message encryption. Do not mix this signing key with Signal identity keys without approved protocol design. No live messages, notifications, camera scanning, or production service introduced. Do not use with sensitive data.

Next: approve Android and Rust build gates, select and validate a maintained production messaging provider (including license and protocol test vectors), then bind approved devices to relay access and implement encrypted session state. Do not use the HPKE lab as a production substitute.
