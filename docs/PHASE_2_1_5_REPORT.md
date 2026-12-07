# HIWAR phase 2.1.5 — two-device verification preparation

Base: 2.1.4B full archive. No production deployment, no new encryption primitives, no notification changes. This phase is a verification gate; physical two-phone acceptance is still open.

## Implemented
- Eight live HTTPS recovery checks with four successive server processes and one disposable SQLite database. Checks simulate loss of responses by discarding/retrying successful operations; they are not packet-level fault injection.
- Optional native endpoint mode using the previously integrated vodozemac executable, to be run in GitHub before APK artifact upload.
- Test TLS certificate generator now includes CA subject key identifier and leaf authority/subject key identifiers and leaf key usage. Verification remains strict. Previous generator was rejected by Python 3.13 strict certificate verification.
- Disabled HTTP keepalive in recovery harness after local runs stalled across server restarts. Re-run completed.
- Updated Arabic two-phone test instructions and APK checksum verification.

## Actual validation
See `phase215-recovery-results.txt`: 8/8 live opaque transport scenarios passed. Acknowledged envelopes were removed from active rows, not necessarily physically erased from storage. This does not establish E2EE, SQLCipher persistence on hardware or production readiness. Native recovery mode and Android build remain unexecuted here (cargo, SDK, adb and Gradle absent). No APK generated in this phase. Physical tests require the user to run the newly built opt-in APK on two disposable Android devices.

## Open issues
The single-contact experimental Olm v2 mode, no account recovery, limited message history and manual sync remain. The UI may clear a draft before a failed send; reload saved state and retry a pending envelope if present. Test TLS certificates must never be installed on non-test devices or distributed publicly; remove after testing. Server is loopback only. Production Rust/PostgreSQL, protocol audit, metadata and lifecycle review are outstanding.

Acceptance: test preparation and reference recovery pass; phase 2.1.5 is not fully accepted until native CI and two-phone results pass.
