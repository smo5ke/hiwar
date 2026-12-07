# System architecture

```mermaid
flowchart LR
  subgraph A[Device A]
    UI[Compose UI] --> D[Domain]
    D --> C[Crypto provider]
    C --> L[Encrypted local store]
    K[Android Keystore] --> C
    C --> N[Transport]
  end
  subgraph S[Server: untrusted for content]
    G[Axum gateway] --> I[Identity and device directory]
    G --> Q[Opaque message queue]
    Q --> P[(PostgreSQL)]
    G --> M[Encrypted object storage]
  end
  subgraph B[Device B]
    R[Transport] --> X[Crypto provider]
    X --> DB[Encrypted local store]
    X --> V[Compose UI]
  end
  N -->|TLS + ciphertext| G
  G -->|TLS + ciphertext| R
```

## Boundaries
Device plaintext exists in process memory while unlocked and may be visible to the recipient. OS and provider integrity are trusted assumptions. The relay sees routing, timing, sizes, authentication and delivery state, not private plaintext. TLS protects transport, not against a malicious relay; contact key verification and future audited key transparency are required to detect key substitution. Infrastructure operators have least privilege. No production logs of payloads, auth tokens or keys.

## Data flows
Enrollment registers device public material after account authorization; private material stays local. Sending persists encrypted outbox state before upload. Relay stores per-device opaque envelopes; client acknowledges only after durable verified local processing. Attachments use client-side authenticated encryption and opaque object identifiers. Recovery is separate from history recovery.

## Failure behavior
Network outage: queue locally, show pending. Invalid ciphertext, changed verified identity, unsupported protocol or unavailable keys: reject/block and surface a clear in-app warning. No plaintext retry. Server can delay/drop messages; availability is not guaranteed.
