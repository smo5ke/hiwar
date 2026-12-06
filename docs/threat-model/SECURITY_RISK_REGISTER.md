# Security risk register

Qualitative provisional likelihood/impact: L low, M medium, H high. All entries open and untested.

| ID | STRIDE | Threat | Asset | Likelihood | Impact | Proposed control | Residual risk | Verification |
|---|---|---|---|---|---|---|---|---|
| R01 | I,T | Server/database compromise | Content, routing metadata | H | H | Private E2EE; minimize retention | Metadata and availability remain exposed | DB/queue inspection and two-device E2EE test |
| R02 | S,T | Malicious directory key substitution | Peer identity | M | H | Fingerprint verification; block verified changes; transparency evaluation | Unverified first contact remains vulnerable | Substitute bundle and require reverify |
| R03 | S,I | Account takeover | Account, device enrollment | M | H | Strong auth, explicit enrollment, rate limits | Recovery social engineering | Unauthorized device enrollment test |
| R04 | I,E | Stolen locked phone | Local keys and messages | M | H | Keystore, encrypted DB, app lock | Unlocked theft or weak device credentials | Physical device lock and storage inspection |
| R05 | I,E | Compromised Android OS | Plaintext and keys | M | H | Platform isolation; limit exposure; warn or block unsupported security | Root-level access can defeat app protection | Controlled compromised-device assessment |
| R06 | T,I | Network interception | Transport credentials and metadata | M | H | TLS validation, E2EE | Traffic analysis persists | Invalid certificate and tampered payload tests |
| R07 | T | Replay and duplicate delivery | Session integrity | M | H | Provider replay handling and transactional dedup | Resource exhaustion | Replay/out-of-order test |
| R08 | T,E | Unauthorized group membership | Group content | M | H | Authenticated membership and epoch updates | Authorized member copying | Removed member future-message test |
| R09 | I | Malicious recipient | Private content | H | H | Clear privacy limitations, block/report | Recipient can copy plaintext | UX and policy review |
| R10 | T,E | Supply chain compromise | Builds, all keys | M | H | Pin dependencies, SBOM, review, signed release | Trusted upstream compromise | Dependency and signature verification |
| R11 | T,E | Malicious app update | All local assets | L | H | Protected signing and reviewed release pipeline | Signing compromise | Reject unsigned/incorrectly signed build |
| R12 | D | Denial of service | Availability | H | M | Quotas, bounded inputs, backpressure | Outage remains possible | Load and oversized request tests |
| R13 | I | Logs/crash reports leak content | Keys, tokens, message text | M | H | Allowlisted operational fields, redaction | Debug tools can expose memory | Synthetic secret scanning |
| R14 | I | Metadata correlation | IP, timing, contacts | H | H | Minimal logs and retention, disclose visibility | Relay can observe delivery graph | Data flow and retention review |
| R15 | S,D | Username enumeration/auth abuse | Account discoverability | H | M | Exact lookup, quotas and generic auth errors | Known usernames discoverable | Rate limit and response consistency tests |
| R16 | T,I | Session state rollback after crash | Key/nonce integrity | M | H | Atomic persistence and provider lifecycle | OS/storage faults | Crash injection before and after commit |
| R17 | R,T | Disputed sender or receipts | Message status | M | M | Authenticated receipts; no legal authorship claim | Recipient can dispute receipt interpretation | Receipt state tests |
| R18 | I | Backup/recovery exposure | Historical content | M | H | Exclude sensitive backup; opt-in encrypted backup deferred | User-created copies remain | Android backup extraction test |
