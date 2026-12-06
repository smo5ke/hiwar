# STRIDE threat model

## Assets and assumptions
Assets: message plaintext, private keys, database key, authentication state, contact identities, group membership, media, routing metadata, release signing keys. Attackers may control network, server/database, a malicious recipient, or stolen device. Trusted assumptions for content confidentiality: uncompromised endpoint and approved provider; authenticated peer identity. Compromised endpoints and coercion cannot be solved by E2EE alone.

Boundaries: UI/process and OS secure storage; device/network; gateway/storage; operator/admin; build/signing pipeline; recipient endpoint. STRIDE categories: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege. See risk register for individual ratings and tests. Repudiation: avoid unnecessary content logs; authenticated delivery receipts do not prove human authorship or legal nonrepudiation.

## Review and release
Reassess model when adding devices, groups, attachments, calls, recovery or changing provider. Track high risks as release gates and document acceptance of residual risks. Test with synthetic data and authorized infrastructure only. No mitigation has been implementation-verified in Phase 0.1.
