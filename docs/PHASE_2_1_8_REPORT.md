# HIWAR phase 2.1.8 — private integration candidate

Status: source delivered, local checks passed; deployment, Rust compilation, container runtime and physical two-device approval pending. Based on phase 2.1.7 full archive. No Android changes; no public deployment.

## Changes
- Explicit `private-test` Rust mode mounts existing backend routes only in a separate private Compose stack. Existing staging health-only path stays unchanged. Health `messaging_enabled=false` remains a public-approval flag, not a private availability indicator. Private startup validates all nine backend tables are visible.
- New stack named hiwar-private-test; DB init applies both migrations before creating the runtime role, only explicit table DML grants and sequence use; no schema creation privileges. Caddy internal CA and TLS 1.3; API allowlist; only host loopback 8443; internal DB/upstream networks. No public client configuration changes.
- Reuse previously built Android localhost debug origin via authorized SSH forwarding plus adb reverse. No independent WAN mobile access; manual CA trust on dedicated test devices only.
- GPG AES-256 encrypted logical backup, no plaintext dump file on host, no overwrite, pipeline failure detection. Isolated restore rehearsal creates a fresh DB, revokes public CONNECT, removes restored sessions; no live restore, rollback or cutover. Passphrase provisioned separately by operator; not part of repository. Not an operational production recovery policy.
- New manually triggered CI runs actual Rust and native Olm tests, builds disposable Compose stack, verifies TLS and allowlist, runs cross-backend contracts and native bidirectional exchange over TLS, checks runtime role and rehearses backup/restore. No APK or secrets published.

## Verification
42 local unittest cases completed: 13 new including actual GPG encryption/decryption with a simulated dump process, 19 prior staging configuration checks, 10 prior Rust layout checks. GPG test rejects truncated archive, overwrite and failed dump; not actual PostgreSQL. Bash syntax and Python compilation checked separately. Rust, Docker, psql unavailable; CI not invoked. No claims of live deployment or security approval.

## Residual risk and next gate
Private test data only. Host administrator can access infrastructure credentials and metadata. Internal DB/API transport is isolated but not TLS. No full dependency lock/pinned container images, operational secret rotation, encrypted disks, backup retention/off-site plan, session state rollback protection or production audit. Restore cannot safely synchronize old server snapshots with advancing client ratchets. A private stack requires authorized access and modern Docker loopback semantics; firewall review mandatory. Do not expose API via public port, do not promote experimental Olm V2. Run both Rust backend and private integration CI, then test on two dedicated Android devices. Only after successful validation choose production client transport and hardening scope.
