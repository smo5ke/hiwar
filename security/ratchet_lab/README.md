# HIWAR native Olm research candidate

This crate contains a source-only adapter to vodozemac 0.11.2. It has NOT been built or executed in the authoring environment. No real messages, remote endpoints, or production keys. See `docs/architecture/RATCHET_LAB.md`.

On a trusted Linux runner with Rust stable and network access:

```sh
cargo test --manifest-path security/ratchet_lab/Cargo.toml
```

Then install Android SDK 35, NDK 28.2.13676358, JDK 17, Gradle 8.9 and cargo-ndk 4.1.2. From the repository root:

```sh
rustup target add aarch64-linux-android x86_64-linux-android
cargo install cargo-ndk --locked --version 4.1.2
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
./scripts/build_ratchet_android.sh
gradle -p android :app:assembleDebug :app:assembleDebugAndroidTest
# Disposable Android device/emulator only. Run after native artifact is packaged.
gradle -p android :app:connectedDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.hiwar.app.RatchetNativeDeviceTest
```

Windows developers may use WSL for native build or the GitHub Actions workflow on an authorized repository. Generated libraries are in debug `jniLibs` only. APK without them keeps the lab disabled. Cargo.lock not generated here because Cargo and network unavailable. Review and commit lockfile on a trusted runner before production work. Never enable a release build based on these tests alone.
