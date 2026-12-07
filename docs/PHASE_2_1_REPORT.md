# HIWAR phase 2.1 — reference messaging milestone

Status: local research milestone passed; production provider selection and Android delivery gate remain **open**. No APK. Prior phases retained. The new relay is explicitly opt-in, loopback only via CLI, and independent from the legacy phase 0.3 relay.

## Executed checks
- `python -m unittest discover -s tests -p test_messaging_lab.py -v`: 25 tests passed (see phase21-messaging-results.txt).
- `python scripts/test_messaging_https.py`: 5 checks passed, separate Uvicorn HTTPS server using a temporary trusted certificate and two independently generated endpoint identities; rejected untrusted TLS, Arabic round-trip, reply, ack and inspected database (phase21-https-results.txt).
- `./scripts/test_crypto_lab.sh`: 32/32 prior assertions passed (phase21-crypto-regression.txt).

## Decisions and blockers
OpenSSL HPKE Auth used for research, not ratcheting production messaging. See [architecture](architecture/MESSAGING_LAB.md) for wire format, authorization, quotas, retained metadata, caveats and library candidates. Python client local replay markers do not provide atomic message persistence. Contact pins and private keys are volatile. Production provider, Android integration, Rust port, independent audit, and formal release remain pending. No read receipts, production group or media features, or APK. No custom cryptographic primitive was introduced.

## Reproduction
From repository root with Python requirements, OpenSSL development headers >=3.5, compiler, pkg-config:
```sh
python -m pip install -r backend/identity_api/requirements.txt
python -m unittest discover -s tests -p test_messaging_lab.py -v
python scripts/test_messaging_https.py
./scripts/test_crypto_lab.sh
```
Only synthetic test data. No server is left running by the tests. Next gate: production ratchet provider build and Android end-to-end integration before expanding real communications to attachments.

## Regression status
A full Python discovery run was interrupted by the 60-second tool timeout after at least 77 explicit `ok` results; no completed full-suite result is claimed. The transcript is retained as phase21-python-regression.txt (partial). A SQLite resource warning in the new revocation fixture was addressed by explicitly closing the connection; the 25 new tests were rerun and passed. A separate warning in a legacy identity test remains to be investigated.
