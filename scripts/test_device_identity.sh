#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
build=$(mktemp -d);trap 'rm -rf "$build"' EXIT
kotlinc android/core/src/main/kotlin/com/hiwar/core/DeviceIdentity.kt android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt tests/kotlin/Phase14Checks.kt -include-runtime -d "$build/checks.jar"
java -jar "$build/checks.jar" > "$build/out"
head -1 "$build/out"
python - "$build/out" <<'PY'
import sys
from backend.identity_api.devices import key,decode,transcript
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
v=dict(line.strip().split('=',1) for line in open(sys.argv[1]) if '=' in line)
pub=decode(v['PUBLIC']);data=decode(v['TRANSCRIPT']);sig=decode(v['SIGNATURE'])
r=dict(purpose='enroll',id='00000000-0000-0000-0000-000000000003',account_id='00000000-0000-0000-0000-000000000001',session_id='00000000-0000-0000-0000-000000000002',target='00000000-0000-0000-0000-000000000004',approver=None,public_key=pub,nonce='AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8',expires=1800000180)
assert data==transcript(r)
key(pub).verify(sig,data,ec.ECDSA(hashes.SHA256()))
print('PASS Python/JVM transcript equivalence and signature verification (2 checks)')
PY
