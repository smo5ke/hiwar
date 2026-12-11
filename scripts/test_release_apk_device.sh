#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:-emulator}
[[ "$mode" == emulator || "$mode" == hardware ]] || { echo 'Usage: test_release_apk_device.sh [emulator|hardware]'; exit 2; }
[[ ${HIWAR_DISPOSABLE_DEVICE:-0} == 1 ]] || { echo 'Only run on a disposable test device; set HIWAR_DISPOSABLE_DEVICE=1'; exit 2; }
: "${ANDROID_SERIAL:?Set ANDROID_SERIAL to the intended disposable device serial}"
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
: "${sdk:?Android SDK missing}"
adb=("$sdk/platform-tools/adb" -s "$ANDROID_SERIAL")
out="$PWD/dist/hiwar-private-release"
(cd "$out"; sha256sum -c SHA256SUMS)
[[ $("${adb[@]}" get-state) == device ]]
abi=$("${adb[@]}" shell getprop ro.product.cpu.abi | tr -d '\r')
[[ "$abi" == arm64-v8a || "$abi" == x86_64 ]] || { echo "Unsupported ABI: $abi"; exit 1; }
api=$("${adb[@]}" shell getprop ro.build.version.sdk | tr -d '\r')
[[ "$api" =~ ^[0-9]+$ ]] && ((api >= 31))
if [[ "$mode" == emulator && "$ANDROID_SERIAL" != emulator-* ]]; then echo 'Expected emulator serial'; exit 1; fi
if [[ "$mode" == hardware && ( "$ANDROID_SERIAL" == emulator-* || $("${adb[@]}" shell getprop ro.kernel.qemu | tr -d '\r') == 1 ) ]]; then echo 'Hardware gate requires physical device'; exit 1; fi
"${adb[@]}" install -r "$out/HIWAR-private-release.apk"
"${adb[@]}" install -r "$out/HIWAR-private-release-androidTest.apk"
classes=com.hiwar.app.AppLaunchDeviceTest,com.hiwar.app.SqlCipherDeviceTest,com.hiwar.app.RatchetNativeDeviceTest,com.hiwar.app.OlmEndpointDeviceTest
expected=5
if [[ "$mode" == hardware ]]; then classes+=,com.hiwar.app.DeviceSigningKeyTest; expected=6; fi
# Independently check the packaged origin against the validated build input.
# The build and device test must use the same ORG_GRADLE_PROJECT setting.
if [[ ${GITHUB_ACTIONS:-false} == true && ! -v ORG_GRADLE_PROJECT_hiwarIdentityOrigin ]]; then
    echo 'Missing validated build origin'; exit 2
fi
expected_origin=${ORG_GRADLE_PROJECT_hiwarIdentityOrigin:-offline}
if [[ "$expected_origin" != offline && ! "$expected_origin" =~ ^https://[a-z0-9.-]+(:8443)?$ ]]; then
    echo 'Invalid expected build origin'; exit 2
fi
log="$out/instrumentation-$mode.txt"
"${adb[@]}" shell am instrument -w -r -e class "$classes" -e hiwarExpectedOrigin "$expected_origin" -e hiwarExpectedBuildType release com.hiwar.app.test/androidx.test.runner.AndroidJUnitRunner | tr -d '\r' | tee "$log"
# adb's exit code alone does not guarantee Android tests passed.
grep -Eq "^OK \\($expected tests?\\)$" "$log"
grep -Eq '^INSTRUMENTATION_CODE: -1$' "$log"
if grep -Eq 'FAILURES!!!|INSTRUMENTATION_FAILED|INSTRUMENTATION_STATUS_CODE: -[12]|shortMsg=' "$log"; then exit 1; fi
(cd "$out"; sha256sum -c SHA256SUMS)
echo "PASS: $mode instrumentation ($expected tests). Not production approval."
