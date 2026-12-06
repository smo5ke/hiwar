# Data inventory

| Data | Purpose | Location/access | Protection |
|---|---|---|---|
| Account ID and username | Account/discovery | Server authorized identity service | TLS, access controls, infrastructure encryption |
| Device IDs and public bundles | Delivery/session setup | Directory service; authorized lookup | Integrity and verification |
| Authentication tokens | Service access | Client secure storage; server token verifier | TLS, hashed opaque verifier where applicable |
| Private keys and ratchet state | E2EE | Authorized device only | Provider and Keystore-wrapped encrypted storage |
| Plaintext private content | User interaction | Unlocked device memory and encrypted local DB | Never sent in plaintext to relay |
| Ciphertext envelopes | Offline delivery | Queue service and recipient | E2EE plus access control |
| Encrypted attachments | File delivery | Object storage and endpoints | Client AEAD; keys delivered inside E2EE |
| IP, time, routing IDs | Transport and abuse prevention | Minimal restricted server processing | Limit logging and retention |
| User-submitted report | Abuse response | Restricted moderation team | Explicit user consent, minimum necessary content |

No phone required, no address-book upload in MVP, no ads/behavioral tracking. User-selected report may disclose selected content voluntarily; never silently upload conversation history. Actual privacy policy and Saudi legal review required before launch.
