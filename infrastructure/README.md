# Infrastructure — Phase 2.1.6

The `staging/` directory contains a single-host Docker Compose foundation for Rust/Axum, PostgreSQL 16 and Caddy HTTPS. It is **health-only**, not a production messaging backend. No reference Python service is exposed. Start with the [Arabic staging instructions](../DEPLOY-STAGING-AR.md). The default bind is localhost; public health is an explicit opt-in. Do not use actual user data. See [architecture and risks](../docs/architecture/HOSTING_FOUNDATION.md).
