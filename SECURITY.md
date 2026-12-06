# Security policy

No release is approved for sensitive use. Current phase: local cryptographic research harness, loopback API reference and unverified Android vault integration; not approved for deployment.
Never include real private messages, keys, tokens or personal data in issue reports, fixtures or logs. Report suspected flaws privately to the project owner through an agreed channel; a public security contact has not yet been established. Include affected version, reproduction using synthetic data, impact and proposed mitigation.

Release gate: independent protocol and application review, signed builds, dependency review, critical/high findings resolved, and documented residual risks. Do not promise immunity to compromise. The server is untrusted for message content; compromised endpoints and recipient copying remain outside the confidentiality guarantee.

Phase 1.1 adds a debug-only Android UI preview with local sample content and a fixed loopback/emulator health client. It does not implement account authentication or encrypt sample messages. Rust foundation exposes health/readiness only and remains unbuilt in the current environment. Never use real sensitive data.

Phase 1.2 adds source for mandatory local PIN, encrypted SQLCipher storage, and optional auth-per-use strong biometrics. Hardware backing is required (StrongBox preferred, TEE fallback); no software-key or plaintext database fallback. Android build and device behavior are unverified. PIN attempt limit is an app-level defense, not a hardware anti-rollback counter. See docs/architecture/LOCAL_VAULT.md for failure behavior and residual risks. Do not store real data.

Phase 1.4: signing device identity is separate from message encryption. First enrollment trusts the account session; additional enrollment requires two signatures. No remote hardware attestation, recovery, key transparency or production relay integration. Android QR and vault pinning code requires device verification. No sensitive use.

## Phase 2.1
The opt-in messaging laboratory uses classical HPKE Auth, not a ratchet. Never use real sensitive data, enable in production, or treat it as a substitute for a reviewed provider. See docs/architecture/MESSAGING_LAB.md.

## Phase 2.1.1
The optional vodozemac JNI adapter is source-only and unverified. Its synthetic local session state is stored through SQLCipher, not a production messaging transport. Do not enable production encryption, release builds or live messaging based on it. See docs/architecture/RATCHET_LAB.md.
