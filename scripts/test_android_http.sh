#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
a= b=
trap 'if [[ -n "$a" ]]; then kill "$a" 2>/dev/null || true; fi; if [[ -n "$b" ]]; then kill "$b" 2>/dev/null || true; fi; rm -rf "$tmp"' EXIT
python -m backend.reference_api --db "$tmp/test.db" --port 18080 > "$tmp/api.log" 2>&1 & a=$!
python - <<'PY' > "$tmp/redirect.log" 2>&1 &
from http.server import HTTPServer,BaseHTTPRequestHandler
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(302); self.send_header('Location','http://127.0.0.1:18080/health'); self.end_headers()
HTTPServer(('127.0.0.1',18081),H).serve_forever()
PY
b=$!
for i in {1..30}; do if curl -fsS http://127.0.0.1:18080/health >/dev/null 2>&1 && [[ $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18081/health) == 302 ]]; then break; fi; sleep .2; done
kill -0 "$a"; kill -0 "$b"
curl -fsS http://127.0.0.1:18080/health
printf '\n'
[[ $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18081/health) == 302 ]]
./scripts/test_android_core.sh --http
