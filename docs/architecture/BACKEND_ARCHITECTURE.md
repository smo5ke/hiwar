# Backend architecture

Rust/Axum/Tokio modular monolith, PostgreSQL, object storage when attachments ship. No production dependencies or versions are pinned in this documentation phase.

Components: API gateway (schema and bounds), authentication (session issuance and rotation), identity (accounts/usernames), device registry (authorized devices and revocation), key directory (public bundles), message relay (opaque per-device queue), media (opaque object upload/download), groups (routing authorization), storage (transactions), observability (minimal redacted operational metrics).

Access controls: verify authenticated account/device and object ownership on each operation. Separate database service roles and migration permissions. TLS 1.3 preferred and required for release unless a reviewed compatibility decision changes it. No public admin API. Rate limits for auth, lookup, uploads and queue usage; generic error responses. Use random opaque IDs, not sequential IDs for public-facing identifiers.

Queue: idempotency per sender-device/client message/recipient-device, bounded envelope size, delivery lease, authenticated acknowledgement, expiry. At-least-once transport; client deduplicates. Multi-device fan-out is explicit and authorized. Operational backups must have bounded retention and restricted access. Backend cannot decrypt E2EE content. A malicious server can still interfere with routing and identity discovery.
