#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
kotlinc android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt tests/kotlin/RenderTransportChecks.kt -include-runtime -d "$work/checks.jar"
java -jar "$work/checks.jar"
