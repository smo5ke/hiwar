# Android architecture

Kotlin, Compose, Gradle Kotlin DSL, minSdk 31 proposed. Unidirectional UI state with ViewModels and domain use cases. UI never owns protocol keys. Core interfaces are defined after provider spike.

| Module | Responsibility | Allowed dependencies |
|---|---|---|
| core:model/common | Immutable domain values | Kotlin stdlib |
| core:crypto | Provider adapter and session orchestration | model, security, storage interfaces |
| core:security | Keystore and device lock | Android platform |
| core:database | Encrypted data persistence | model, security |
| core:network | TLS, authentication transport, opaque envelopes | model |
| core:session | App lock, account state | core contracts |
| core:designsystem/localization | Compose theme, accessible bilingual resources | UI tooling |
| feature:* | ViewModels, screens and use cases | core public interfaces |
| app | Dependency composition and navigation | all public interfaces |

Feature modules: onboarding, authentication, conversations, messaging, contacts, groups, channels, media, calls, devices, privacy, settings. Create modules only when implemented. No feature-to-feature internal imports.

Lock and storage: use Android Keystore-backed wrapping key for database and provider state where direct key storage is unavailable; bind access to device security when supported. Disable sensitive auto-backup and task previews, use FLAG_SECURE on private screens, avoid plaintext temp files and shared clipboard by default. BiometricPrompt for local access; lock on timeout/background policy. Detect unsupported secure storage and fail closed; a compromised OS can still read unlocked data.
