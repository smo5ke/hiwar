# حوار | HIWAR — Android encrypted messenger

0.3.4 private Android Release pilot — signed opt-in build candidate; production gates remain pending.

HIWAR (formerly CIPHER) is an independent Android-first messenger. Private communications are intended to use mandatory end-to-end encryption. No external notifications are allowed. This repository includes architecture, an executed Linux cryptographic laboratory, a local API reference, Android Compose preview source, SQLCipher/Keystore integration source and Rust foundation source. No APK or production-approved cryptographic system is included.

## Start here
- [Arabic private Release build and signing guide](RELEASE-AR.md)
- [Current Arabic Render + Aiven pilot guide](RENDER-AIVEN-AR.md)
- [Render + Aiven technical report](docs/RENDER_AIVEN_REPORT.md)
- [Arabic consolidated build and database guide](START-HERE-AR.md)
- [UI Alpha report and limitations](docs/UI_ALPHA_REPORT.md)
- [Phase 2.1.6 staging report](docs/PHASE_2_1_6_REPORT.md)
- [Arabic staging deployment guide](DEPLOY-STAGING-AR.md)
- [Hosting architecture](docs/architecture/HOSTING_FOUNDATION.md)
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
See [build guide in Arabic](BUILD-APK-AR.md), [phase report](docs/PHASE_2_1_2_REPORT.md), and [network integration gate](docs/architecture/RATCHET_NETWORK_GATE.md). The unified CI job builds debug APKs, verifies native libraries/signatures and runs the exact APKs on an emulator before publishing any downloadable artifact. This workflow is supplied, not run. No APK is included. `./scripts/build_debug_apk.sh` is the local build/package entry point; use the dedicated disposable-device test script afterwards. This historical debug gate does not enable production messaging. The separate 0.3.4 private Release workflow is opt-in; production approval remains pending.

## Phase 2.1.4B
See [report](docs/PHASE_2_1_4B_REPORT.md) and [local two-device test guide (Arabic)](TEST-OLM-AR.md). Experimental, default-off; no production use.

### Phase 2.1.5 — two-device verification

See [Arabic local test instructions](TEST-OLM-AR.md) and [phase report](docs/PHASE_2_1_5_REPORT.md). The recovery harness (`python scripts/test_olm_recovery_https.py`) exercises a disposable loopback TLS relay; add `--native` with the built reference executable to exercise Olm. Physical Android verification is still required. Not a production release.

## Phase 2.1.7 — Rust/PostgreSQL migration candidate
See [Arabic CI guide](RUST-BACKEND-AR.md) and [phase report](docs/PHASE_2_1_7_REPORT.md). New local-only account/device/Olm transport routes and additive PostgreSQL schema are supplied as uncompiled Rust source. Python reference and staging public health-only routing remain unchanged. Run **HIWAR Rust backend integration** on GitHub to verify actual Rust and PostgreSQL behavior. No production approval or Android APK changes.

## Phase 2.1.8 — private Rust integration candidate
See [private test guide in Arabic](PRIVATE-SERVER-AR.md) and [phase report](docs/PHASE_2_1_8_REPORT.md). Separate loopback-only Compose test stack, explicit DB role grants, private TLS and encrypted backup/isolated restore rehearsal. Run **HIWAR private server integration** manually. Reuse the localhost debug APK via authorized SSH/ADB forwarding; no public messaging or production release. Runtime gates are not executed in the local development environment.

## Private internet pilot (0.3.1)
See [INTERNET-PILOT-AR.md](INTERNET-PILOT-AR.md) for opt-in private Tailscale HTTPS staging and two-phone synthetic-message testing. Not production-ready.


## 0.3.2 Northflank sandbox pilot (synthetic data only)
Use [NORTHFLANK-AR.md](NORTHFLANK-AR.md) for the managed PostgreSQL/TLS deployment and invitation-gated Android preview. No production or release approval; run **HIWAR Northflank pilot verification** before exposing the service. Existing loopback and tailnet modes remain available.
