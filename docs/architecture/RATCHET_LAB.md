# Phase 2.1.1 — Olm Double Ratchet integration candidate

Status: source integration only; native dependency and Android runtime unverified. No production use.

## Decision and scope
- Candidate provider: vodozemac 0.11.2, pinned exactly, Apache-2.0 upstream. Olm (Double Ratchet with asynchronous 3DH), not Signal/PQXDH; do not claim post-quantum protection. Upstream audit does not cover this integration or later releases automatically.
- Use the published Olm v1 configuration (AES-256 and 64-bit truncated HMAC), not the experimental v2 feature. Review tag length and protocol choice before release; do not imply 256-bit authentication.
- No implementation of custom ratchet primitives. The Rust crate calls Account and Session APIs. Two synthetic accounts are created on one device; an initial pre-key exchange consumes Bob's one-time key, then both directions exchange fixed messages. The pair is intentionally local and is not a private conversation between independent devices.
- Separate device keys from phase 1.4 and the HPKE relay from phase 2.1 remain unchanged. Neither is a production fallback. No connection between the new Olm lab and live relay yet.

## State and lifecycle
```mermaid
flowchart LR
  UI[Settings - debug lab] --> C[Kotlin controller]
  C --> L[Load revision and state from SQLCipher]
  L --> J[JNI - bounded byte arrays]
  J --> V[vodozemac - synthetic endpoints]
  V --> T[Transactional compare and commit]
  T --> S[Report committed round]
```

Only a successful native operation followed by a successful SQL transaction increments the round. A state error, missing library, locked vault, or stale revision fails closed. Existing stored data is not silently recreated on error. `ratchet_lab` is a dedicated single-row table for this synthetic test only, with a 1 MiB state limit and 1000-round limit. A session pickle is sensitive, not encrypted by serialization itself: it must stay inside the existing SQLCipher vault. Kotlin and Rust temporary buffers are cleared where possible, but complete memory erasure is not guaranteed (serialization, native/JVM and DB copies). No raw pickle or key crosses network or logs. Closing the vault drops the database handle; the lab creates no persistent native handles. Delete action is logical row deletion, not forensic erasure. User-facing chat screens still show local preview messages, not ratchet-protected network messages.

## Next acceptance gates (not met)
1. Download dependency on trusted runner, generate/review Cargo.lock, SBOM, vulnerability and license scans, verify upstream release/checksums and build host Rust tests; confirm pin remains appropriate.
2. Build NDK native libraries and APK; run Android instrumentation on supported devices, including vault lock, restart, and wrong-key cases. Review memory and panic handling, main-thread latency, NDK/16KB page compatibility, binary integrity and device policy.
3. Implement independent per-device account/one-time-prekey management, authenticated binding to verified phase 1.4 device keys and explicit contact verification. Server must allocate prekeys atomically and enforce authorization; no downgrade to HPKE; authenticate routing context inside encrypted payload.
4. Design per-device session storage, simultaneous initiation/session selection, transactional durable outbox with exact-ciphertext retry, inbox deduplication and commit before ACK, limits and revocation. Address SQLCipher rollback, key loss, secure deletion limits, skipped message keys and backups. No claim of production-ready until independent audit and end-to-end tests.
5. Integrate real Android messaging UI only after these gates. Continue no-notification policy. No server deployment authorized by this phase.

## References
- https://github.com/matrix-org/vodozemac
- https://docs.rs/vodozemac/0.11.2/vodozemac/olm/index.html
- https://docs.rs/vodozemac/0.11.2/vodozemac/olm/struct.Account.html
- https://docs.rs/vodozemac/latest/vodozemac/olm/struct.Session.html
- https://docs.rs/vodozemac/latest/vodozemac/olm/struct.SessionConfig.html
