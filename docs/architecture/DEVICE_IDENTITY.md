# Device identity (phase 1.4, reference only)

## Scope and trust boundaries
Signing identity is independent of messaging keys. ECDSA P-256/SHA-256, canonical DER SubjectPublicKeyInfo and DER ECDSA signatures use Android Keystore/JCA and Python cryptography. No private key is sent to the reference server. Android source prefers StrongBox, falls back to TEE, rejects software keys and never replaces an existing alias silently. This is a local hardware check, not remote attestation; a software client can register a valid signing key on the reference API. The signing key is not independently bound to per-use biometric authentication. A compromised process may request signatures. This is not PQ authentication, Signal, MLS or production E2EE.

## Enrollment and revocation
The account session is required for all endpoints. The first device is trust-on-first-enrollment under the account session; if an attacker steals the account before enrollment they can bootstrap a device. Subsequent devices require candidate possession and an active enrolled device's signature on the same explicit transcript. The approver must validate account, action, candidate key and user intent independently before signing. Challenge creation and completion are separate, with expiry (180 seconds), one-use successful consumption and atomic policy recheck in SQLite. A challenge is bound to the initiating session and account; completion after logout, expiration, approval revocation or a competing first enrollment is denied. Revocation requires an active device signature. Last-device revocation is forbidden; no automatic recovery or rebootstrap. Device revocation only removes directory authorization and approval ability; it does not revoke unrelated bearer sessions, erase device data, or rotate any E2EE keys. Maximum eight active devices, 64 historical entries, eight outstanding challenges per account. These limits and no recovery are alpha policy decisions, not production UX.

## Wire format
All JSON fields follow `protocol/identity-openapi.json`. Binary fields use canonical unpadded base64url. Transcript is ASCII, fields separated by LF and final LF:
```
HIWAR-DEVICE-V1
purpose
challenge_id
account_id
initiating_session_id
target_device_id
approver_device_id_or_dash
lowercase_hex_SHA256_of_target_SPKI
base64url_32_byte_nonce
unix_expiry_seconds
```
Signature is ECDSA SHA-256 over these exact bytes, not the base64 encoding. Candidate signature required for enroll; approver signature required for non-bootstrap enroll and revoke. Revoke must not include candidate signature. Do not sign arbitrary bytes from a server: reconstruct the transcript and validate the intended operation. Server checks current state within the same write transaction as mutation. The API reference uses Python/SQLite and loopback TLS; do not expose publicly. No authorization for the legacy relay is created.

## Contact verification
QR text: `HIWAR-VERIFY-V1:<account UUID>:<device UUID>:<SHA256 SPKI lowercase hex>`. This is public identity data, not a private key or login credential. Only verify a code obtained directly from the contact via an independent authenticated channel, then compare it with the independently fetched directory key. Android UI source renders a QR via ZXing and accepts pasted decoded text; integrated camera scanning is not implemented. Verified fingerprints are pinned in the local SQLCipher vault per owner account/contact/device. The pin is not silently overwritten, and a manual recheck warns if that device is missing/revoked or has a different key. New device IDs are not implicitly trusted. No automated directory monitoring, key transparency, remote attestation or contact-key pin reset UX exists. Pins are not used by the message relay yet. A malicious server can conceal or substitute unverified entries. QR matching cannot guarantee a real-world identity without independent exchange.

## Client coverage
Android preview supports first device enrollment, registry display, own QR and pasted-code verification only. Second-device approval and revocation are implemented and exercised at the API level, not wired into Android UI. No pairing transport is implemented. Android SDK/Gradle and Rust toolchain absent; build, instrumentation, vault migration, QR rendering and Keystore behavior require physical-device testing. Android source remains debug-only.

References: https://developer.android.com/privacy-and-security/keystore ; https://developer.android.com/reference/android/security/keystore/KeyInfo ; https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ec/ .
