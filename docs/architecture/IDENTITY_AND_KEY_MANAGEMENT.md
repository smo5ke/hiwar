# Identity and key lifecycle

Account ID is random and stable; username is a mutable discovery alias, not a cryptographic identity. Account authentication authorizes service access; device authentication binds an authorized device; contact verification authenticates the peer's identity key. Use passkeys as a candidate; recovery design and fallback policy remain open. Do not use SMS as required identity.

| Stage | Requirement |
|---|---|
| Create | Provider-generated identity keys and prekeys from platform CSPRNG; no private uploads |
| Register | Authenticated device registration; signed public bundles per selected protocol |
| Discover | Validate provider bundle; compare fingerprint or QR through independent channel |
| Change | Block sending to changed verified identities until explicit reverification |
| Protect | Hardware-backed wrapping where available, StrongBox preferred when supported; inspect actual security level |
| Rotate | Use provider session/prekey lifecycle; serialized per-session updates |
| Revoke | Stop future delivery to revoked device; update affected groups; existing copies cannot be erased remotely |
| Recover | Account recovery does not restore message keys; optional encrypted backups deferred |
| Delete | Delete local keys and stored state on confirmed reset; disclose flash/backup limits |

No private device keys on server. StrongBox is optional hardware; TEE or reviewed fallback policy must be evaluated. Direct Keystore key types do not cover all protocol-specific keys; wrap unsupported key types with a non-exportable supported key. New-device enrollment requires existing-device authorization or explicit recovery with identity-change warning. Key transparency design is an unresolved release gate for strong malicious-directory protection.
