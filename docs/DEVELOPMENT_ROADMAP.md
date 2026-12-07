# Roadmap and exit gates

| Phase | Deliverable | Exit gate |
|---|---|---|
| 0.1 | Architecture, risks, privacy, ADRs | Documentation checks + owner review |
| 0.2 | Cryptographic provider spike | Exact artifacts, tests, license decision, device compatibility |
| 0.3 | Versioned wire/API contracts | Schema, error semantics, auth and retention review |
| 1.1 | Android and Rust skeleton | Reproducible debug build, local backend health |
| 1.2 | Encrypted storage | Real SQLCipher/Keystore tests |
| 1.3 | Accounts and authentication | Auth and abuse tests |
| 1.4 | Device identities and contact verification | Enrollment/revocation/key change tests |
| 2.1 | Private text E2EE | Two real clients, ciphertext-only server, retry/crash tests |
| 2.2 | Media and richer messages | Encrypted files and UI state tests |
| 3 | Private groups/channels | Membership/epoch tests; provider gate |
| 4 | Calls and multi-device | Media E2EE, lifecycle and device authorization |
| 5 | UI polish, beta and audit | Accessibility, performance, no notifications, independent review |

No phase is treated as implemented merely because a document exists. Preserve prior tests and review new residual risks before progressing.
