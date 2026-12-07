# Opt-in Olm reference transport (2.1.4A)

Endpoint: POST /v1/olm-reference/command. Disabled by default; loopback TLS CLI flag `--olm-reference`. No real Olm encryption is implemented by this relay. The original lab remains independent.

A request contains device_id, nonce (UUID), timestamp (integer seconds), action, body, signature (canonical base64url without padding, DER ECDSA P-256 / SHA-256). The signed transcript is `HIWAR-2.1.4-COMMAND` plus LF plus sorted compact ASCII JSON with session_id, device_id, nonce, timestamp, action, body. Bearer token must identify the same account and session. All signed data use the same canonical JSON rules. See executable `olm_relay.py` and `OlmReferenceWire.kt` for exact fields.

| Action | Body fields | Effect |
|---|---|---|
| publish | curve, proof | register public Curve25519 identity; proof binds device, key and provider |
| prekey | public_key, proof | publish signed public one-time key bound to identity |
| lookup | username | return enrolled public identities |
| claim | recipient_device_id, claim_id | atomically consume one available public prekey, retry same ID |
| send | recipient_device_id, message_id, provider, kind, ciphertext, envelope_signature | enqueue opaque envelope, signature binds sender and all other fields |
| sync | empty object | return up to 50 queued envelopes |
| ack | delivery_id | acknowledge only own delivery; remove envelope logically |
| status | message_id | query own sent message |

Provider tag `hiwar-olm-v2-reference`; kind 0 prekey, 1 normal. Separate domains IDENTITY, PREKEY and ENVELOPE (prefix HIWAR-2.1.4-). Ciphertext base64url is bounded 16..8192 bytes, not parsed by the relay. Recipient must verify the pinned contact identity, verify prekey proof and message signature, check native Olm v2 operation and commit state and message atomically before acknowledgement. No downgrade to HPKE or plaintext. No proof of reading.

Protocol research references: https://docs.rs/vodozemac/latest/vodozemac/olm/index.html and https://spec.matrix.org/latest/client-server-api/ . This is not a Matrix-compatible API. See report for limitations.
