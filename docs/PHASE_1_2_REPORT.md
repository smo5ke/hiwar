# HIWAR — Phase 1.2 report

Date: 2026-12-05. Built on the original phase 1.1 archive. Source implementation delivered; Android build/device acceptance pending.

## Delivered
- `android/core/.../PinEnvelope.kt`: JCA PBKDF2-HMAC-SHA256/AES-GCM local PIN wrapping and attempt policy.
- `android/app/.../security/Vault.kt`: SQLCipher encrypted preview snapshot, Keystore-backed key wrapping and biometric enrollment/unlock, fail-closed handling.
- `MainActivity.kt`: mandatory lock screen, strong biometric platform prompt, app lock on stop, idle and manual lock, persisted demo data, error UI, Arabic/English.
- Manifest biometric permission, no notification permission; Gradle AAR and instrumentation setup; CI compiles test APK as well as debug APK.
- `SqlCipherDeviceTest.kt`: device test source; not executed.
- `scripts/test_android_vault.sh`, `tests/kotlin/Phase12Checks.kt`, `tests/test_phase12_layout.py`; design and device test checklist.

## Actual tests run
| Suite | Result | Scope |
|---|---|---|
| JVM PIN wrapping | 20/20 | Real JCA crypto and PIN/attempt policy |
| Previous Kotlin core and HTTP | 25/25 | Real JVM and local API |
| Python unittest | 63/63 | Previous tests plus 8 new static source guardrails |
| Previous Linux OpenSSL lab | 32/32 | Real experimental HPKE and ML-KEM assertions |
| Total | 140/140 | Mixed local checks, not Android or audit |

Logs are in `phase12-*-results.txt`. No Gradle, Android SDK, device, SQLCipher Android native runtime, or Rust toolchain available here. Android code has not been compiled, SQLCipher device test has not executed, and no APK generated. Dependency version pinned against documented API, resolution/compatibility unverified. No production E2EE or real account authentication. Prior Rust gate remains open.

## Decisions and residual risks
Mandatory local PIN 8–12 digits; 10 attempts (application counter only); 120-second idle lock; StrongBox then TEE, software keys rejected. Optional per-use strong biometric key; no forgotten PIN recovery or PIN change yet. App-private encrypted snapshot size limit 512 KiB. Crash during initial setup may require destructive reset. UI-thread crypto/storage may stall. Memory clearing best-effort; compromised OS or running process can defeat controls. No auto-deletion or destructive recovery. Review dependency security, licensing, native logs, and key hierarchy before release. See LOCAL_VAULT.md for test checklist.

## Acceptance
Source delivery: completed. Local checks: passed. Android build, instrumented SQLCipher, real Keystore/biometrics, UX and audit: not accepted yet. Recommended next gate is device validation before account authentication (1.3). Release disabled.
