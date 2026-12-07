# Messaging semantics — not wire specification

```mermaid
sequenceDiagram
 participant A as Sender device
 participant S as Relay
 participant B as Recipient device
 A->>A: Verify peer, encrypt, persist outbox
 A->>S: Submit opaque envelope
 S-->>A: Durable queue receipt
 B->>S: Foreground sync
 S-->>B: Opaque envelope
 B->>B: Authenticate, decrypt, persist atomically
 B->>S: Delivery acknowledgement
 S->>S: Delete acknowledged envelope
```

Logical envelope: version, opaque envelope ID, sender/recipient routing device IDs as required, ciphertext, expiry, bounded size. Exact encoding and authenticated fields must be decided with provider in Phase 0.3. Treat routing data as untrusted; authenticate message context using provider-supported mechanisms. No plaintext content in envelope outside provider ciphertext. Content type, edits, reactions, replies and attachment metadata belong inside encrypted content.

Retries resend the same committed ciphertext for the same recipient device and message; never regenerate ciphertext with reused key/nonce. Persist ratchet updates and outbox/inbox transactionally; crash recovery and concurrent sends must not roll back state. Deduplicate authenticated messages; enforce provider replay and skipped-key limits. Queue receipt is not recipient delivery. Invalid ciphertext is never rendered or acknowledged as successfully delivered. Expired envelopes are not guaranteed delivered. Delete/expiration are best-effort remote UI semantics, not guaranteed erasure.

## Phase 0.3 update
The tested transport contract is defined in `protocol/TRANSPORT.md` and `protocol/openapi.json`. This does not approve provider-specific cryptographic wire encoding or client key lifecycle.
