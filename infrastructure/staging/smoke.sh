#!/usr/bin/env bash
# Run only against the disposable localhost staging stack, not a deployed user service.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
grep -qx 'HIWAR_DOMAIN=localhost' .env
grep -qx 'HIWAR_EDGE_BIND=127.0.0.1' .env
ca=$(mktemp)
trap 'rm -f "$ca"' EXIT
for i in $(seq 1 60); do
    if docker compose exec -T edge cat /data/caddy/pki/authorities/local/root.crt > "$ca" 2>/dev/null && \
       curl --noproxy '*' --cacert "$ca" --tlsv1.3 -fsS --max-time 3 https://localhost/health >/dev/null 2>&1; then break; fi
    sleep 2
done
curl --noproxy '*' --cacert "$ca" --tlsv1.3 -fsS --max-time 5 https://localhost/health | python3 -c 'import json,sys; a=json.load(sys.stdin); assert a=={"status":"ok","mode":"rust-staging-foundation","messaging_enabled":False}'
# Do not bypass certificate validation, even for a local preview.
if curl --noproxy '*' --tlsv1.3 -fsS --max-time 5 https://localhost/health >/dev/null 2>&1; then
    echo 'Unexpected trust of the disposable CA' >&2; exit 1
fi
[ "$(curl --noproxy '*' -sS -o /dev/null -w '%{http_code}' --max-time 5 http://localhost/health)" = 308 ]
[ "$(curl --noproxy '*' --cacert "$ca" -sS -o /dev/null -w '%{http_code}' --max-time 5 https://localhost/ready)" = 404 ]
[ "$(curl --noproxy '*' --cacert "$ca" -sS -o /dev/null -w '%{http_code}' --max-time 5 -X POST https://localhost/v1/auth/register)" = 404 ]
[ "$(curl --noproxy '*' --cacert "$ca" -sS -o /dev/null -w '%{http_code}' --max-time 5 -X POST https://localhost/v1/messages)" = 404 ]
# Verify internal readiness and database permissions as the runtime role.
docker compose exec -T api curl -fsS http://127.0.0.1:8080/ready | python3 -c 'import json,sys; assert json.load(sys.stdin)["status"]=="ok"'
docker compose exec -T db bash -euc '
    export PGPASSWORD=$(cat /run/secrets/db_runtime_password)
    args=(-h 127.0.0.1 -U hiwar_runtime -d hiwar -v ON_ERROR_STOP=1 -At)
    [[ $(psql "${args[@]}" -c "SELECT schema_version FROM public.hiwar_schema_metadata") == 1 ]]
    if psql "${args[@]}" -c "CREATE TABLE public.forbidden(id int)" >/dev/null 2>&1; then exit 1; fi
    if psql "${args[@]}" -c "UPDATE public.hiwar_schema_metadata SET schema_version=2" >/dev/null 2>&1; then exit 1; fi
    if psql "${args[@]}" -c "CREATE ROLE forbidden LOGIN" >/dev/null 2>&1; then exit 1; fi
'
# Verify database outage surfaces as not ready, then restore and re-check.
docker compose stop db
[ "$(docker compose exec -T api curl -sS --max-time 6 -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/ready)" = 503 ]
docker compose start db
for i in $(seq 1 60); do
    if docker compose exec -T api curl -fsS --max-time 4 http://127.0.0.1:8080/ready >/dev/null 2>&1; then break; fi
    sleep 2
done
docker compose exec -T api curl -fsS --max-time 4 http://127.0.0.1:8080/ready >/dev/null
printf '%s\n' 'Staging smoke passed (health-only, no real accounts or messages).'
