#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
kotlinc android/core/src/main/kotlin/com/hiwar/core/PinEnvelope.kt tests/kotlin/Phase12Checks.kt -include-runtime -d "$build/checks.jar"
java -jar "$build/checks.jar"
