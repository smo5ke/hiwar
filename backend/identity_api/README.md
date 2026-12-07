# HIWAR account reference (local synthetic testing only)
Run from repository root with Python dependencies:
```
python -m pip install -r backend/identity_api/requirements.txt
python -m backend.identity_api --db /path/to/private/test.db --cert /path/to/test-cert.pem --key /path/to/test-key.pem
```
Loopback port 8443 by default. A valid trusted TLS certificate matching the configured hostname is required for clients. Do not disable verification. `bash scripts/test_identity_tls.sh` creates temporary test certificate/truststore and exercises JVM-to-server HTTPS; deletes secrets on exit. Do not expose this reference publicly. The legacy relay uses a separate DB and its own local-only port 8080. Never share DBs. Account tokens cannot authorize the relay. See `docs/architecture/ACCOUNT_IDENTITY.md` and `protocol/identity-openapi.json`.

Phase 1.4 adds `/v1/crypto-devices` and `/v1/crypto-directory/{account_id}` endpoints. See `docs/architecture/DEVICE_IDENTITY.md`. Account tokens still cannot authorize the relay.
