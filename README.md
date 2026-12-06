# حوار | HIWAR — Android encrypted messenger

Phase 2.1.1 (source integration; native/Android gates pending) | Opt-in local encrypted messaging research | Device signing identity reference | Isolated account authentication reference and Android account UI source, Android local encrypted vault source, Rust foundation, local API and cryptographic laboratory | 2026-12-05

HIWAR (formerly CIPHER) is an independent Android-first messenger. Private communications are intended to use mandatory end-to-end encryption. No external notifications are allowed. This repository includes architecture, an executed Linux cryptographic laboratory, a local API reference, Android Compose preview source, SQLCipher/Keystore integration source and Rust foundation source. No APK or production-approved cryptographic system is included.

## Start here
- [Phase 2.1.1 report](docs/PHASE_2_1_1_REPORT.md)
- [Ratchet research design](docs/architecture/RATCHET_LAB.md)
- [Phase 2.1 report](docs/PHASE_2_1_REPORT.md)
- [Messaging research architecture](docs/architecture/MESSAGING_LAB.md)
- [Messaging lab API contract](protocol/messaging-lab-openapi.json)
- [Phase 1.4 report](docs/PHASE_1_4_REPORT.md)
- [Device identity design](docs/architecture/DEVICE_IDENTITY.md)
- [Phase 1.3 report](docs/PHASE_1_3_REPORT.md)
- [Account identity design](docs/architecture/ACCOUNT_IDENTITY.md)
- [Identity reference](backend/identity_api/README.md)
- [Identity API contract](protocol/identity-openapi.json)
- [Phase 1.2 report](docs/PHASE_1_2_REPORT.md)
- [Local vault design](docs/architecture/LOCAL_VAULT.md)
- [Phase 1.1 report](docs/PHASE_1_1_REPORT.md)
- [Android build instructions](android/README.md)
- [Rust foundation](backend/rust_server/README.md)
- [Phase 0.3 report](docs/PHASE_0_3_REPORT.md)
- [Transport contract](protocol/TRANSPORT.md)
- [OpenAPI](protocol/openapi.json)
- [Local backend](backend/reference_api/README.md)
- [Phase 0.2 report](docs/PHASE_0_2_REPORT.md)
- [Scope](docs/PROJECT_SCOPE.md)
- [System architecture](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [Cryptography](docs/architecture/CRYPTOGRAPHIC_ARCHITECTURE.md)
- [Threat model](docs/threat-model/THREAT_MODEL.md)
- [Risk register](docs/threat-model/SECURITY_RISK_REGISTER.md)
- [Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Phase 0.1 report](docs/PHASE_0_1_REPORT.md)
- [Crypto lab](security/crypto_lab/README.md)

## Run local checks
Requires Linux with OpenSSL development headers/runtime >= 3.5, C11 compiler, pkg-config, Bash and Python 3. Use synthetic data only.

```sh
./scripts/test_android_vault.sh
./scripts/test_crypto_lab.sh
SANITIZE=1 ./scripts/test_crypto_lab.sh
python3 -m pip install -r backend/identity_api/requirements.txt
./scripts/test_identity_tls.sh
python3 -m unittest discover -s tests -v
```

The C lab uses OpenSSL HPKE Auth and independently tests ML-KEM-768. This does not verify the intended Signal/MLS messaging provider. The replay cache is volatile, and HPKE here lacks recipient-compromise forward secrecy. Never use the lab in a production app. See report for other limitations.

## Phase 1.2 and next gate
Local demo records are now intended to persist in SQLCipher, with a PIN-wrapped random database passphrase, hardware-backed Android Keystore outer wrapping, optional strong biometric unlock, and background/idle locking. The Android source has not been built or run in this environment. Only JVM PIN cryptography, layout assertions, prior API, Kotlin health and Linux crypto checks were executed. No APK, production E2EE, or sensitive-use approval. Run the Android build and physical-device storage/biometric tests before accepting phase 1.2, and retain the prior Rust build gate. The next phase is account authentication only after the storage gate. Project distribution license remains undecided.

## Phase 1.3
The isolated account API and JVM HTTPS transport have been exercised locally. Android Compose and Rust build gates remain pending. The account API grants no message or device-key privileges; its Android UI is disabled for networking until a trusted HTTPS origin is configured at build time. Next: device identity and authorization after prior build gates.

## Phase 1.4
Device enrollment and revocation use one-use signed challenges; Android hardware signing, QR display, and contact pinning source are unbuilt. Device keys do not authorize the legacy relay. Run `./scripts/test_device_identity.sh` with Kotlin/JDK and Python dependencies. See phase report for limits.

## Phase 2.1
Run `python -m unittest discover -s tests -p test_messaging_lab.py -v` and `python scripts/test_messaging_https.py`. Research only, opt-in local route; no production fallback, Android integration, or approved ratchet. See the phase report.

## Phase 2.1.2 — APK build gate (not executed on Android)
See [build guide in Arabic](BUILD-APK-AR.md), [phase report](docs/PHASE_2_1_2_REPORT.md), and [network integration gate](docs/architecture/RATCHET_NETWORK_GATE.md). The unified CI job builds debug APKs, verifies native libraries/signatures and runs the exact APKs on an emulator before publishing any downloadable artifact. This workflow is supplied, not run. No APK is included. `./scripts/build_debug_apk.sh` is the local build/package entry point; use the dedicated disposable-device test script afterwards. Real messaging and release remain disabled.
