#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$PWD/dist/hiwar-private-release"
rm -rf -- "$out"
: "${HIWAR_KEYSTORE_PATH:?Set absolute keystore path}"
: "${HIWAR_KEYSTORE_PASSWORD:?Missing keystore password}"
: "${HIWAR_KEY_ALIAS:?Missing key alias}"
: "${HIWAR_KEY_PASSWORD:?Missing key password}"
[[ "$HIWAR_KEYSTORE_PATH" == /* && -s "$HIWAR_KEYSTORE_PATH" ]]
export ORG_GRADLE_PROJECT_hiwarPrivateRelease=true
export ANDROID_HOME="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK not configured}}"
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export ANDROID_NDK_ROOT="$ANDROID_NDK_HOME" ANDROID_NDK="$ANDROID_NDK_HOME"
bash scripts/check_android_build_env.sh
bt="$ANDROID_HOME/build-tools/35.0.0"
bash scripts/build_ratchet_android.sh release
gradle -p android --no-daemon :app:clean :core:test :app:assembleRelease :app:bundleRelease :app:assembleReleaseAndroidTest :app:lintRelease
apk=android/app/build/outputs/apk/release/app-release.apk
aab=android/app/build/outputs/bundle/release/app-release.aab
test_apk=android/app/build/outputs/apk/androidTest/release/app-release-androidTest.apk
test -s "$aab" && test -s "$test_apk"
python3 scripts/verify_apk.py "$apk"
python3 scripts/verify_apk.py --bundle "$aab"
"$bt/zipalign" -c -P 16 -v 4 "$apk"
"$bt/apksigner" verify --verbose --print-certs "$apk"
"$bt/apksigner" verify --verbose --print-certs "$test_apk"
cert() { "$bt/apksigner" verify --print-certs "$1" | sed -n 's/^Signer #1 certificate SHA-256 digest: //p'; }
app_cert=$(cert "$apk")
[[ -n "$app_cert" && "$app_cert" == "$(cert "$test_apk")" ]]
# JAR signing is used for AAB; a self-signed Android upload certificate is normal.
LC_ALL=C jarsigner -verify "$aab" | grep -F 'jar verified.'
bundle_cert=$(LC_ALL=C keytool -printcert -jarfile "$aab" | sed -n 's/^[[:space:]]*SHA256: //p' | head -n 1 | tr -d ':' | tr '[:upper:]' '[:lower:]')
[[ -n "$bundle_cert" && "$bundle_cert" == "$app_cert" ]]
badging=$("$bt/aapt" dump badging "$apk")
grep -E "^package: name='com.hiwar.app' " <<< "$badging"
if grep -q '^application-debuggable' <<< "$badging"; then echo 'Release must not be debuggable'; exit 1; fi
permissions=$("$bt/aapt" dump permissions "$apk")
if grep -Eq 'android.permission.(POST_NOTIFICATIONS|FOREGROUND_SERVICE[^ ]*)' <<< "$permissions"; then echo 'Unexpected notification/service permission'; exit 1; fi
mkdir -p "$out"
cp "$apk" "$out/HIWAR-private-release.apk"
cp "$aab" "$out/HIWAR-private-release.aab"
cp "$test_apk" "$out/HIWAR-private-release-androidTest.apk"
cp security/ratchet_lab/Cargo.lock "$out/ratchet-Cargo.lock"
(cd "$out"; sha256sum HIWAR-private-release.apk HIWAR-private-release.aab HIWAR-private-release-androidTest.apk ratchet-Cargo.lock > SHA256SUMS)
echo 'Private release package checks passed; device tests and production approval are separate.'
