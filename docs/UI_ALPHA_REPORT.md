# HIWAR 0.3.0 UI Alpha — consolidated UI development report

Baseline: HIWAR phase 2.1.8 full archive. This is a source-only UI alpha, not a completed product. No public-server access, crypto-provider changes, release enablement, database migrations or notification/camera/microphone permissions were added.

## Implemented
- New Compose workspace with Chats, Contacts, Calls, and Spaces tabs, local search and conversation filters, and access to the existing isolated account flow. Reuses existing theme, Arabic/English and screen direction.
- Chat message edit/delete on the active local chat only, via the existing ViewModel and vault persistence path. No change to vault schema. Incoming messages and other chats cannot be edited/deleted by these methods. No claim of physical secure erasure.
- Attachment menu, voice/video call preview, group/channel setup dialogs, clearly labelled preview-only, with no file access, camera/microphone access, room creation, calling or upload. Draft group/channel inputs live only in composition memory. Newly introduced dialogs explicitly use SecureFlagPolicy.SecureOn.
- Existing IME insets ownership remains at Scaffold; chat composer has one-to-three lines and navigation-bar padding; device check still required.
- Existing account, device, native Olm, SQLCipher and server gates are preserved. The Android launch test now accepts the explicit loopback-only Olm build configuration as well as the default offline build. Version code incremented to 25; APK artifact label updated. No modification to native libraries, server code or deployment configuration.

## Actual validation in this environment
- `bash scripts/test_android_core.sh`: 34 passing JVM checks (23 baseline and 11 new edit/delete tests). Existing Java URL deprecation warning remains.
- `python -m unittest discover -s tests -p test_ui_consolidation.py -v`: 8 passing source guards.
- Re-run `test_phase12_layout.py` (8), `test_phase214b_layout.py` (8), `test_ratchet_layout.py` (7), `test_apk_build_gate.py` (21): 44 passing static/build-gate checks. These are not Compose/Android runtime tests.
- Total: 34 JVM checks and 52 static/build-gate checks. Full regression suite was not rerun.
- No Gradle, Android SDK, Rust/Cargo, Docker or device runtime was available here; no APK, Compose compile, instrumented Android test, Rust build, or deployed database was produced in this turn. GitHub workflow changes have not been run here.

## Required acceptance on GitHub and physical devices
Build and install the debug APK, test tabs, Arabic and English, dark and light mode, local send/edit/delete after relock, dialog screen protection, keyboard spacing, existing PIN/biometric lock and previous Olm test flow. Run the existing Rust and private-server integration workflows before bringing up PostgreSQL. No production use or real private communications. The next milestone is runtime verification and completion of media/group/call functionality and independent Internet connectivity, not simply adding a database URL.
