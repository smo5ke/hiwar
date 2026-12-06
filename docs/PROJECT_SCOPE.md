# Scope and product requirements

## Product
Android-first independent messenger; Arabic/English, RTL/LTR and light/dark UI. Proposed minSdk 31; target SDK to be selected against Play rules at build time. Username plus opaque account ID; phone not required. Initial release may use one device per account, with explicit replacement and no automatic historical-key recovery.

## Milestones
MVP: account/device enrollment, contact verification, private text conversations, encrypted local store, foreground sync, blocking, delivery state and settings. Then encrypted attachments, private groups/channels, richer message actions, multi-device, calls and optional public channels. Public broadcast is not confidential and must be explicitly labeled; no public channels in MVP.

## Nonfunctional constraints
Mandatory private E2EE; no plaintext fallback; no push notification SDK, notifications or badges outside the app. No ad SDKs or behavioral analytics. Accessible UI and clear failure states. Server must not access private content or recipient decryption keys. Design for future scaling, but start with modular monolith. No claim of anonymity, guaranteed deletion from other devices, or unconditional security.

## Out of scope for 0.1
All deployable app/backend code, production provider selection, APK, real account data, live infrastructure, stores, legal clearance and independent audit. Product name, license and commercial strategy are provisional.
