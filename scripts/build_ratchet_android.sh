#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
: "${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to an installed Android NDK}"
command -v cargo >/dev/null
cargo ndk --version >/dev/null
# Build in a staging directory; never mistake leftover binaries for a successful build.
output="$root/android/app/src/debug/jniLibs"
rm -rf -- "$output"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
cd security/ratchet_lab
# First run resolves a lockfile for review. All subsequent commands use the same lock.
if [[ ! -f Cargo.lock ]]; then cargo generate-lockfile; fi
cargo test --locked
cargo ndk -t arm64-v8a -t x86_64 --platform 31 -o "$stage" build --release --locked --lib
for abi in arm64-v8a x86_64; do
  test -s "$stage/$abi/libhiwar_ratchet_lab.so"
done
mkdir -p "$output"
cp -R "$stage/." "$output/"
