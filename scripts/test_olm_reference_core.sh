#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
kotlinc android/core/src/main/kotlin/com/hiwar/core/{OlmReferenceWire,DeviceIdentity,IdentityTransport}.kt tests/kotlin/OlmReferenceChecks.kt -include-runtime -d "$work/checks.jar"
java -jar "$work/checks.jar" tests/kotlin/olm_reference_vectors.txt
