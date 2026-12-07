# HIWAR backend
- `reference_api/`: executable Python/SQLite contract reference (Phase 0.3). Synthetic data only. All earlier endpoints remain available locally.
- `rust_server/`: Phase 1.1 Axum/Tokio/PostgreSQL source foundation. Process health and database readiness only. Initial migration is schema metadata; no auth, account or relay endpoints are exposed. Build/migration tests not run locally. See module README.
Neither implementation is a production service. No approved production crypto provider yet. Do not expose these servers to untrusted networks.
