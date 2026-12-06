# HIWAR | حوار — Phase 0.2 execution report

**Status: local cryptographic laboratory completed; production provider acceptance remains open.**

## Changes
- Renamed project CIPHER to HIWAR (Arabic public name: حوار), preserving the phase 0.1 design and tests. Phase 0.1 report remains a historical snapshot.
- Added `security/crypto_lab/hiwar_lab.h`, `hiwar_lab.c`, `test_lab.c`, `README.md` and `scripts/test_crypto_lab.sh`.
- Updated root documentation and dependency evaluation. Added real logs `crypto-validation-results.txt`, `crypto-sanitizer-results.txt`, and reran `validation-results.txt`.

## Executed results
| Check | Result |
|---|---|
| Local C11 build, warnings treated as errors | Pass |
| HPKE and separate ML-KEM lab assertions | 32/32 |
| Same assertions with address/undefined behavior sanitizers | 32/32; no sanitizer finding in this run |
| Random 128-byte payload roundtrips per run | 100 |
| Existing architecture checks | 8/8 |

An initial run produced 30/31 passing assertions: the zero-byte roundtrip failed. The lab now explicitly rejects zero-byte messages at both ends, and the tests cover the rejection. The underlying library behavior was not fully investigated; no claim that empty messages are supported. A separate negative test intentionally demonstrates that resetting volatile replay state permits replays. A passing limitation test is not evidence of persistent replay protection.

## Dependencies and decisions
- OpenSSL runtime 3.5.5 in local Linux environment. Development package reports version 3.5.7 via pkg-config. This discrepancy is recorded, not treated as a verified release artifact. Compiler and build metadata are in `crypto-environment.txt`.
- OpenSSL is Apache-2.0 licensed; no third-party binaries are distributed in this source archive. Verify supply chain and dependency notices before release. No independent audit of this integration.
- libsignal is a production individual-messaging candidate, not exercised here. Its AGPLv3 obligations and unsupported external API usage require owner/license review. PQXDH and Triple Ratchet support in the exact chosen Android artifact remains to be verified. MLS group provider remains pending.
- HPKE Auth is a scoped experiment only, not a fallback for production messaging. Its static recipient key does not provide recipient-compromise forward secrecy or a ratchet. ML-KEM probe alone does not make the messenger post-quantum.
- No new crypto primitives or custom ratchet added. No Android APK, actual network relay, persistent state, or device hardware-backed tests.
- PyCryptodome installation was attempted and unavailable from configured package sources; switched to already-installed OpenSSL HPKE. Rust and Android SDK/Gradle were not found on PATH. This phase uses a C test harness, not a change to the Kotlin/Rust product architecture.

## Remaining acceptance gates
1. Choose and approve actual maintained messaging provider and exact Android artifacts, hashes and licenses.
2. Compile and test on real Android target/ABI, including lifecycle, Keystore integration, secure state transactions and recovery.
3. Validate provider's protocol vectors, interoperability, forward secrecy, post-compromise security, and key substitution defenses. No official HPKE known-answer vectors were run in this lab.
4. Review metadata, persistent replay/ordering and abuse controls, group membership security and independent security audit.
5. Phase 0.3 may specify provider-neutral API and wire envelopes while this provider gate remains open; do not freeze cryptographic wire format or start a production encryption integration before approval.

## References
https://github.com/signalapp/libsignal
https://signal.org/docs/specifications/pqxdh/
https://signal.org/docs/specifications/doubleratchet/
https://www.rfc-editor.org/rfc/rfc9180.html
https://docs.openssl.org/3.5/man3/OSSL_HPKE_CTX_new/
https://docs.openssl.org/3.5/man7/EVP_KEM-ML-KEM/
