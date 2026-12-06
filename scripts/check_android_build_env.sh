#!/usr/bin/env bash
set -euo pipefail
mode=${1:-build}
[[ "$mode" == build || "$mode" == device ]] || { echo 'Usage: check_android_build_env.sh [build|device]' >&2; exit 2; }
failed=0
need(){ if ! command -v "$1" >/dev/null; then echo "MISSING command: $1"; failed=1; fi; }
for c in java gradle cargo rustc rustup python3; do need "$c"; done
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
ndk=${ANDROID_NDK_HOME:-${sdk:+$sdk/ndk/28.2.13676358}}
if [[ -z "$sdk" || ! -f "$sdk/platforms/android-35/android.jar" ]]; then echo 'MISSING Android SDK platform 35'; failed=1; fi
for f in zipalign apksigner aapt; do
  if [[ -z "$sdk" || ! -x "$sdk/build-tools/35.0.0/$f" ]]; then echo "MISSING Build Tools 35.0.0: $f"; failed=1; fi
done
if [[ -z "$ndk" || ! -f "$ndk/source.properties" ]] || ! grep -Eq '^Pkg.Revision[[:space:]]*=[[:space:]]*28\.2\.13676358[[:space:]]*$' "$ndk/source.properties"; then echo 'MISSING NDK 28.2.13676358'; failed=1; fi
if command -v java >/dev/null; then
  if ! java -version 2>&1 | grep -Eq 'version "17([.]|")'; then echo 'Expected JDK 17 (set JAVA_HOME/PATH)'; failed=1; fi
fi
if command -v gradle >/dev/null; then
  if ! gradle --version | grep -Eq '^Gradle 8\.9$'; then echo 'Expected Gradle 8.9'; failed=1; fi
fi
if command -v cargo >/dev/null; then
  if ! cargo ndk --version >/dev/null 2>&1; then echo 'MISSING cargo-ndk'; failed=1; fi
fi
if command -v rustup >/dev/null; then
  for t in aarch64-linux-android x86_64-linux-android; do
    if ! rustup target list --installed | grep -Fxq "$t"; then echo "MISSING Rust target: $t"; failed=1; fi
  done
fi
if [[ "$mode" == device && ( -z "$sdk" || ! -x "$sdk/platform-tools/adb" ) ]]; then echo 'MISSING platform-tools/adb'; failed=1; fi
if ((failed)); then echo 'Build preflight: BLOCKED (no APK produced)'; exit 1; fi
echo 'Build preflight: PASS (tool presence only)'
