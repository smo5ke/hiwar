# HIWAR Phase 2.1.1 — implementation report

Status: PARTIAL — source integration and JVM orchestration completed; native/Android approval blocked. Built from the Phase 2.1 ZIP without replacing the preceding work.

- Added pinned vodozemac dependency and Rust JNI adapter for a synthetic two-party prekey and bidirectional Olm exchange, session serialization/restoration and error handling.
- Added Kotlin session controller, SQLCipher transactional store, explicit local debug lab panel, build script and CI gates, Rust unit tests and Android instrumentation source.
- No live ratchet relay, Android APK, device tests, cryptographic Double Ratchet execution, or production approval. No new notification permission or service.
- Actual environment: no Cargo/Rust/Gradle/Android SDK; DNS failed for package index/Maven. No Cargo.lock generated. The previous OpenSSL HPKE lab remains a separate research prototype.
- Actual tests: 14 JVM orchestration checks using a non-cryptographic test double, 7 new static integration checks plus 23 previous layout/architecture checks (30 total). See phase211-kotlin-results.txt and phase211-python-results.txt. 32/32 previous HPKE/ML-KEM assertions passed, recorded in phase211-hpke-regression.txt. Total: 76 checks passed in this turn, including regression checks, not 76 cryptographic ratchet tests. Seven native Rust tests and one Android integration test are supplied but NOT RUN. A static test initially failed due to a missing assertion argument after extracting the SQLCipher store; fixed and rerun successfully.
- Decisions: fixed vodozemac 0.11.2 candidate, standard Olm v1 (64-bit truncated MAC), debug only, two local synthetic peers, 1 MiB state/1000 rounds maximum, no production fallback. Main-thread synthetic operations still need performance review. No production protocol approved. See docs/architecture/RATCHET_LAB.md for full residual risks and next gates.
