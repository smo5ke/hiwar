# HIWAR phase 1.2 — local vault

Status: developer alpha source; not compiled on Android and not security-approved. The local vault is independent of the production messaging protocol and holds only fictional preview records.

## Key hierarchy

```mermaid
flowchart TD
    P[App PIN 8–12 digits] --> K[PBKDF2-HMAC-SHA256 600000 iterations, random 16-byte salt]
    K --> I[Inner AES-256-GCM wrapping]
    D[Random 32-byte database passphrase] --> I
    I --> O[Outer AES-256-GCM wrapping]
    H[Android Keystore StrongBox or TEE key] --> O
    O --> M[App-private wrapped envelope]
    D --> S[SQLCipher database]
    D --> B[Optional separate biometric AES-GCM envelope]
    A[Auth-per-use strong biometric Keystore key] --> B
```

The PIN envelope uses a version byte, random salt and 96-bit nonce, and a 128-bit GCM tag; fixed domain-specific AAD. The outer key is non-exportable and hardware-backed; StrongBox is attempted first and TEE accepted only when StrongBox is unavailable. The biometric path is optional, uses a separate per-operation key bound to platform BiometricPrompt CryptoObject, and is invalidated on biometric enrollment changes. No plaintext DB fallback and no secret PIN persisted. The outer device key is not gated by Android per-operation user auth, so the PIN path works independently of biometric enrollment. The app requires a secure Android lock at vault creation. This does not protect against compromise of the running app or OS.

## Storage and lifecycle

App-private `noBackupFilesDir/hiwar-v1.db`; SQLCipher community AAR 4.10.0 pinned for the existing build toolchain, pending dependency security/licensing review and upgrade before release. Encrypted snapshot stores only sample profile, language, theme, sample messages and next message ID, no network credentials. Bound SQL parameters, single statement atomic update, no ordinary unlock creation flag, explicit non-deleting corruption handler. Snapshot limited to 512 KiB encoded; exceeding limit fails closed and retains prior saved state. No plaintext DB code. Wrapped key blobs and attempt metadata in private SharedPreferences; backup disabled and transfer excluded. Java SQLCipher log target disabled and native log level requested NONE after opening; verify actual Logcat behavior before release. No push or notification permission. The native library is not bundled in this ZIP; Gradle must resolve it.

OnStop, manual lock and 120 seconds without user interaction close database, drop current UI state and zero owned byte buffers where feasible; outstanding biometric callbacks are invalidated. An activity recreation locks instead of transferring sensitive UI data. A PIN field uses remember, not saved instance state; lock epoch clears fields when locked again. Java/Kotlin immutable strings, UI snapshots, provider copies, native buffers and keyboard/OS memory are not guaranteed to be erased immediately. Locking is not a guarantee of memory erasure or prevention of all screenshots. FLAG_SECURE is maintained.

## Attempt policy and failure handling

Ten PIN attempts, recorded synchronously before decrypt; correct PIN or a successful previously enrolled biometric unlock resets the counter. No clock-based bypass; no automatic destructive wipe. If exhausted and no usable biometric, data cannot be recovered in this alpha. Clearing app data in Android settings is destructive and only for starting over, not recovery. No PIN-change flow yet. Missing database, missing key, broken metadata, interrupted setup, corrupted ciphertext or unavailable hardware fails closed; no silent key regeneration on ordinary unlock. First setup persists envelope before database creation; a crash between the two can make vault unusable and require destructive reset. The attempt count is app-level metadata, not a hardware-enforced anti-rollback mechanism; a compromised app or privileged attacker may bypass it or cause denial of service. The PIN has low entropy compared with a random key even with PBKDF2. Independent review of this local key-wrapping composition is required.

## Device gate (not executed)

1. Build debug APK and instrumentation APK. Run the SQLCipher test and verify wrong key rejection, no plaintext marker, and original file unchanged.
2. On a physical Android 12+ test phone with secure screen lock, create vault; check wrong PIN and successful unlock; save Arabic and English dummy text, force-stop, reopen and verify data. Inspect test logs and backup behavior.
3. Test manual lock, home/app switch, screen off, rotation, process kill, idle timer, and cancel prompt; verify no chat or PIN remains visible and stale prompt cannot unlock.
4. Test biometric enrollment, cancellation, unlock, disabling, Android biometric enrollment change and key invalidation, and PIN fallback. Strong biometrics may include face or other Class 3 modality, not necessarily fingerprint only.
5. Test ten failed attempts and process restarts; verify no alternate path except previously enabled strong biometrics. Test missing key/DB and corrupted envelopes using disposable app data; do not perform on real records. Test devices with and without StrongBox; confirm software-only devices fail closed.
6. Review crash consistency, native logging, page-size ABI support, key handling, low-memory behavior, accessibility, UI latency, and dependency licenses/security. Move blocking KDF and DB operations to a serialized background worker before production, with cancellation and lifecycle-race tests. Current alpha serializes them on the UI thread and can briefly stall.

## References
- https://github.com/sqlcipher/sqlcipher-android/tree/v4.10.0
- https://central.sonatype.com/artifact/net.zetetic/sqlcipher-android/4.10.0
- https://developer.android.com/privacy-and-security/keystore
- https://developer.android.com/identity/sign-in/biometric-auth
- https://www.zetetic.net/sqlcipher/sqlcipher-api/
