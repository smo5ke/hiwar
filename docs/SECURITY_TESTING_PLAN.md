# Security validation plan

| Gate | Required evidence | Status |
|---|---|---|
| G0 | Repository docs, decision/risk register, references | Documentation checks only |
| G1 | Provider known-answer, interoperability, tamper/replay and identity-change tests | Not run |
| G2 | Android Keystore/SQLCipher physical-device tests, backup and lock checks | Not run |
| G3 | Backend authz, queue idempotency, abuse limits, TLS and DB inspection | Not run |
| G4 | End-to-end two-device tests, network failure and crash recovery | Not run |
| G5 | No notification runtime checks across supported Android versions | Not run |
| G6 | Dependency scan, SBOM, secrets scan, signed build verification | Not run |
| G7 | Independent security assessment, remediation and risk acceptance | Not run |

Map mobile testing to OWASP MASVS/MASTG and backend testing to ASVS. Use actual provider test vectors, property tests and fuzzing of bounded parsers. Test backup/restore, group removal and key replacement before those features ship. Keep test fixtures synthetic. Report expected/actual results and environment. No assertion of certification.

References: https://mas.owasp.org/ ; https://owasp.org/www-project-application-security-verification-standard/
