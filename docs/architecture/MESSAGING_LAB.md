# Phase 2.1 — opt-in encrypted messaging research

**Synthetic data only. Not a production E2EE provider. No Android integration or APK.** The existing Android demo, identity UI, vault, and Rust foundation are unchanged. The legacy relay is not joined to the new account service. The new Python reference route is absent unless `messaging_lab=True` or the local TLS CLI uses `--messaging-lab`.

## Decision
OpenSSL 3.5 HPKE Auth, RFC 9180: X25519 DHKEM, HKDF-SHA256, AES-256-GCM, separate context per message. ECDSA P-256 from phase 1.4 signs key bindings and commands. No bespoke cryptographic primitives. Application encoding and authorization are research-only, not an independently reviewed protocol. Candidate production provider: vodozemac Olm (Apache-2.0, classical double ratchet); compare libsignal (AGPLv3, external use unsupported, PQXDH/ratchet options). Neither library installed/built or approved; require version selection, license and audit review, Android integration, persistent ratchet state, authenticated device-list and prekey management, crash atomicity, known-answer/interoperability and security review. No fallback to HPKE after production integration. ML-KEM laboratory is separate and does not make messaging post-quantum secure.

References: https://www.rfc-editor.org/rfc/rfc9180.html ; https://docs.openssl.org/3.5/man3/OSSL_HPKE_CTX_new/ ; https://github.com/matrix-org/vodozemac ; https://github.com/signalapp/libsignal .

## Flow
```mermaid
sequenceDiagram
 participant A as Endpoint A
 participant R as Local research relay
 participant B as Endpoint B
 A->>R: Account auth + device enrollment + signed public key binding
 B->>R: Account auth + device enrollment + signed public key binding
 A->>R: Signed directory lookup
 B->>R: Signed directory lookup
 Note over A,B: Compare composite fingerprints out of band
 A->>A: HPKE Auth encrypt (AAD binds sender, recipient, message ID, provider)
 A->>R: Signed send command, ciphertext only
 B->>R: Signed sync command
 R->>B: Encrypted envelope
 B->>B: Authenticate and decrypt, persist replay marker
 B->>R: Signed ack (remove logical ciphertext from queue)
 A->>R: Signed status request
```

## API contract
POST `/v1/e2ee-lab/command` with bearer account session plus device signature. `device_id`, `nonce` (canonical UUID), `timestamp` integer epoch seconds (within 90 seconds), `action`, `body`, `signature` (canonical unpadded base64url DER ECDSA). Sign domain `HIWAR-2.1-COMMAND` + LF + ASCII JSON sorted keys, no whitespace, session ID included. See `security/messaging_lab/wire.py` for exact canonical encoding. Only Python-to-Python tested. Body fields must match action exactly.

| Action | Body keys | Result |
|---|---|---|
| publish | public_key, proof | published; key immutable in this lab |
| directory | account_id | active device bundles with signed key binding |
| send | recipient_device_id, message_id, enc, ciphertext, provider | delivery receipt |
| sync | none (empty object) | up to 50 queued envelopes |
| ack | delivery_id | recipient-owned receipt |
| status | message_id | sender-owned receipt |

Provider fixed `research-hpke-auth-v1`; 32-byte raw X25519 keys/encapsulation; ciphertext 17–4112 bytes; plaintext 1–4096 bytes. Distinct key-binding and AAD domains. Device ownership and active state checked every command. Nonces kept 181 seconds, signed commands scoped to session and action, persistent duplicate-send receipts for 8 days from creation. 100 queued messages per recipient, 500 sends per sender per rolling day, 1000 live nonces per device. Expiry/revocation cleanup on successful commands only; 7-day queue expiry. No notifications or push services. Polling only. Delivery ack is not a read receipt. No guaranteed physical deletion from SQLite pages/backups.

## Residual risks / next gates
- Static recipient private-key compromise can decrypt previously captured HPKE ciphertexts. No forward secrecy against recipient compromise, no post-compromise recovery, no PQ confidentiality. Do not enable for real users.
- Relay observes account/device IDs, timing, sizes, routing and public keys. It can block, reorder and withhold messages and directory entries. Independent fingerprint verification is mandatory in lab; compromised endpoint or mistaken out-of-band verification defeats guarantees. No key transparency or signed global device list.
- Separate Python endpoint processes/objects hold private keys in memory, not Android hardware. Pins are in memory; replay markers are persisted but not encrypted. No durable plaintext store or atomic history/ack transaction: crash after replay insert can lose display, repeated deliveries may need manual handling. Endpoint key loss cannot be recovered. No key rotation, multi-device fanout, history sync, read receipts, media, or groups. No automatic client synchronization loop.
- Server cannot validate that opaque bytes actually encode encrypted content; only clients using the engine encrypt before send. No traffic-analysis resistance, global abuse controls, background pruning, scalable persistence, or independent audit. Server runtime remains local Python/SQLite, not Rust/PostgreSQL.
- No Android SDK/Gradle/Rust build verification. Android UI stays local demo deliberately. Never connect it to this research route as a production fallback. Release gate remains closed.
