# HIWAR 2.1.4B — source integration, pending native/Android build

Status: implemented source-level per-device Olm v2 integration, not production ready. Base: delivered 2.1.4A-full ZIP. No APK produced or remote CI executed in this environment. No access to the user's GitHub repository. No public server deployment.

## Changes
- Native vodozemac 0.11.2 endpoint uses independent Account and optional Session pickle per device. Uses experimental session config v2 (full MAC), not the previous local v1 lab. It never falls back to HPKE. State/keys are not sent to relay.
- Kotlin Android JNI wrapper, signed command client, explicit independently compared fingerprint, fixed peer pin and fresh directory verification. Account/session/device authorization retained. Only one peer device per account/device/origin.
- SQLCipher endpoint table: atomic revision-checked state, history, claim ID and pending signed ciphertext; commit before send, commit before acknowledgement. Retry sends exactly same body/signature. State is scoped to account/device/origin; store invalid on vault close/reopen.
- Debug-only account screen with manual publish, username lookup, verification, send, retry and sync. Network feature off by default. No notification changes, no background polling, no screenshot policy change. Local preview retained.
- Local TLS test setup and opt-in GitHub workflow input. Native Rust test, host HTTPS end-to-end test, and separate Android SQLCipher instrumentation test added as build gates; all pending execution on actual CI.

## Actual checks in this environment
14 Python relay tests; 14 Kotlin wire/signature checks; 4 local HTTPS opaque-envelope checks; 8 new static integration checks; 21 APK build-gate tests on fixture packages; 7 existing ratchet layout checks. Total 68 checks (not cryptographic validation of the new native library). Also parsed workflow YAML, checked Bash/Python syntax, and generated and verified local CA/server certificate with OpenSSL. Native cargo/Android SDK/Gradle/adb absent: no native compilation or JNI/SQLCipher test run, no full Android compile/lint, no real native message through HTTPS run. See phase214b-validation.txt.

## Residual risks and limitations
- Experimental Olm v2 feature requires interoperability and security review. No PQ security, no formal protocol audit. Prior v1 lab remains separate.
- Serialized private state and plaintext are held in JVM/JSON and Rust temporary memory; best-effort byte-array wiping does not guarantee memory erasure. No rollback-resistant storage. Vault encryption is at rest only.
- One active peer/device, manual sync, 100 messages per local state, 4096 UTF-8 bytes per message, at most one pending outbox envelope and one outstanding unpublished/prepublished prekey. No simultaneous first-contact recovery, key rotation, device migration, history pruning, multi-device fanout, delivery/read receipts in UI or reset/recovery. Unknown or invalid inbox envelopes can prevent progress; queue/claim exhaustion and malicious relay DoS remain possible. A stalled/expired outbox requires future recovery flow. No trusted server transparency mechanism. Session authentication is still subject to earlier account/device limitations.
- Explicit opt-in only at https://localhost:8443 over ADB reverse. Debug localhost accepts user-installed CA; no TLS verification bypass. Test CA should be removed after use. Local server is Python/SQLite, never expose it publicly. Public hosting, production backend, abuse protections and third-party audit remain future gates.
- No evidence of APK running after these changes. Existing working APK remains the user's known-good build; use disposable devices and synthetic accounts only. Do not clear vault or replace a device key to repair errors.
