#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# No distributable APK unless every build/package gate succeeds. Device tests are separate.
out="$PWD/dist/hiwar-2.1.2"
rm -rf -- "$out"
export ANDROID_HOME="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK not configured}}"
# Select the pinned side-by-side NDK before preflight; ignore runner defaults.
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export ANDROID_NDK_ROOT="$ANDROID_NDK_HOME"
export ANDROID_NDK="$ANDROID_NDK_HOME"
bash ./scripts/check_android_build_env.sh
bt="$ANDROID_HOME/build-tools/35.0.0"
bash ./scripts/build_ratchet_android.sh
gradle -p android --no-daemon :app:clean :core:test :app:assembleDebug :app:assembleDebugAndroidTest :app:lintDebug
apk=android/app/build/outputs/apk/debug/app-debug.apk
test_apk=android/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
test -s "$test_apk"
python3 scripts/verify_apk.py "$apk"
"$bt/zipalign" -c -P 16 -v 4 "$apk"
"$bt/apksigner" verify --verbose "$apk"
"$bt/apksigner" verify --verbose "$test_apk"
"$bt/aapt" dump badging "$apk" | grep -E "^package: name='com.hiwar.app.dev' "
# Check merged, not just source manifest.
permissions=$("$bt/aapt" dump permissions "$apk")
if grep -Eq 'android.permission.(POST_NOTIFICATIONS|FOREGROUND_SERVICE[^ ]*)' <<< "$permissions"; then echo 'Unexpected notification/service permission'; exit 1; fi
mkdir -p "$out"
cp "$apk" "$out/HIWAR-debug.apk"
cp "$test_apk" "$out/HIWAR-debug-androidTest.apk"
cp security/ratchet_lab/Cargo.lock "$out/ratchet-Cargo.lock"
(cd "$out"; sha256sum HIWAR-debug.apk HIWAR-debug-androidTest.apk ratchet-Cargo.lock > SHA256SUMS)
echo 'APK build/package checks passed. NOT device-tested or release-approved.'
