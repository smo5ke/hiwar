# Cryptographic architecture — decision pending

## Candidate design
Individual sessions: investigate maintained Signal-compatible implementation supporting PQXDH and the ratchet variants actually exposed by its API. PQXDH does not imply post-quantum identity authentication or total quantum resistance. Triple Ratchet is a candidate, not a claim of implementation support in any chosen artifact. Do not implement specifications from scratch. Forward secrecy and post-compromise security depend on correct state evolution and threat assumptions.

Private groups: MLS RFC 9420 and architecture RFC 9750; evaluate maintained provider, credential validation, membership updates and group state persistence. Standard MLS suites must not be marketed as quantum-resistant without verified support.

Local protection: SQLCipher candidate; random database key protected by Android Keystore wrapping key. Attachment AEAD: evaluate vetted streaming library with authenticated chunk ordering and length; do not devise framing or nonce scheme independently. AES-GCM/XChaCha20-Poly1305 are candidates only within an approved library construction. Argon2id candidate for recovery passphrase derivation, parameters benchmarked on supported devices. TLS 1.3 protects transport.

## Provider gate
Record exact artifact and hash, dependency licenses, public security reviews, Android ABI support, API stability, supported suites, known-answer tests, tampering/replay/ordering tests, persistence atomicity and device benchmarks. No provider currently approved. No crypto shim or plaintext fallback is allowed in production builds.

## References
- https://signal.org/docs/specifications/pqxdh/
- https://signal.org/docs/specifications/doubleratchet/
- https://github.com/signalapp/libsignal
- https://www.rfc-editor.org/rfc/rfc9420.html
- https://www.rfc-editor.org/info/rfc9750/
- https://developer.android.com/privacy-and-security/keystore
- https://www.zetetic.net/sqlcipher/license/

## Phase 0.2 status
A local OpenSSL HPKE Auth research harness and separate ML-KEM-768 probe now exist under `security/crypto_lab/`. They must not be imported into production clients. HPKE does not offer recipient-compromise forward secrecy; the volatile replay cache is not production defense. See `docs/PHASE_0_2_REPORT.md`. Signal/MLS provider gate is still unresolved.
