#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
build=$(mktemp -d); pid=''
trap 'if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi; rm -rf "$build"' EXIT
port=$(python -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost -keyout "$build/key.pem" -out "$build/cert.pem" >/dev/null 2>&1
keytool -importcert -noprompt -alias hiwar_test -file "$build/cert.pem" -keystore "$build/trust.p12" -storetype PKCS12 -storepass changeit >/dev/null 2>&1
kotlinc android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt tests/kotlin/Phase13Checks.kt -include-runtime -d "$build/checks.jar"
python -m backend.identity_api --db "$build/db" --cert "$build/cert.pem" --key "$build/key.pem" --port "$port" & pid=$!
for i in {1..30}; do if curl --cacert "$build/cert.pem" -fsS "https://localhost:$port/openapi.json" >/dev/null 2>&1; then break; fi; sleep .3; done
java -jar "$build/checks.jar" "https://localhost:$port" untrusted
java -Djavax.net.ssl.trustStore="$build/trust.p12" -Djavax.net.ssl.trustStorePassword=changeit -jar "$build/checks.jar" "https://localhost:$port"
