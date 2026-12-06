# Local contract reference (Python/FastAPI + SQLite)

This is an executable API reference, not the planned Rust/Axum/PostgreSQL production backend. Do not deploy or expose it; no real user data. No TLS, authentication recovery, secure pairing, rate limiting, provider validation, key transparency or scheduled purge. All session and queue operations use SQLite transactions. The server can accept arbitrary bytes as opaque payload; it does not verify E2EE. Dependencies listed are direct tested versions only, not a full transitive lock/SBOM or security review.

From repository root, with Python 3.13 and an isolated virtual environment:

```sh
python -m pip install -r backend/reference_api/requirements.txt
python -m backend.reference_api --db /tmp/hiwar-lab.sqlite --port 8080
```

Open `http://127.0.0.1:8080/docs` for local API exploration. Use synthetic data only. Stop with Ctrl+C. Explicit cleanup:

```sh
python -m backend.reference_api --db /tmp/hiwar-lab.sqlite --purge
```

Run `python -m unittest discover -s tests -v`. The loopback crypto test additionally requires a Linux C compiler, pkg-config and OpenSSL >= 3.5; the previous C lab is reused without changing its crypto code. The runner uses a temporary database and generated identities. No generated database, token or key is distributed. See `../../protocol/TRANSPORT.md` for full semantics.
