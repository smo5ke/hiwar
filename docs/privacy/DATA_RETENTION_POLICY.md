# Proposed data retention — subject to product/legal approval

| Data | Proposed limit | Deletion |
|---|---|---|
| Pending envelopes | 7 days or earlier authenticated delivery ACK | Scheduled purge and immediate queue removal after ACK |
| Account/public keys | Active account/device lifetime | Remove on revocation/deletion, retain only reviewed minimum for security |
| Auth sessions | Short-lived access; refresh expiry to be chosen in 0.3 | Revoke on logout/device revocation |
| Operational security logs | 7 days | Automatic expiry; no content/token fields |
| Database backups | 14 days maximum | Expiry and restore-time deletion reconciliation |
| Attachments | Deferred: define download availability before media launch | Reference-aware expiry and orphan cleanup |
| Local history | User controlled | App deletion/reset; flash and other recipient copies not guaranteed erased |
| Abuse reports | Deferred, documented purpose and bounded term | Access-controlled expiry after case resolution |

Numbers are proposed engineering defaults, not legal conclusions. The relay may observe IP, time, device routing and message sizes even without storing message content. No anonymous-service claim. Backup recovery must not resurrect revoked devices or acknowledged queue items.
