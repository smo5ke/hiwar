#!/usr/bin/env bash
# GitHub disposable runner only; never run on a real server.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 1
sudo systemctl start postgresql.service
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=HIWAR-CI-Root -keyout "$work/ca.key" -out "$work/ca.crt" -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign,cRLSign >/dev/null 2>&1
openssl req -newkey rsa:2048 -nodes -subj /CN=localhost -keyout "$work/server.key" -out "$work/server.csr" >/dev/null 2>&1
printf 'subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n' > "$work/ext"
openssl x509 -req -in "$work/server.csr" -CA "$work/ca.crt" -CAkey "$work/ca.key" -CAcreateserial -days 1 -extfile "$work/ext" -out "$work/server.crt" >/dev/null 2>&1
sudo install -m 644 "$work/ca.crt" /usr/local/share/ca-certificates/hiwar-ci.crt
sudo update-ca-certificates >/dev/null
sudo install -o postgres -g postgres -m 600 "$work/server.key" /var/lib/postgresql/hiwar-ci.key
sudo install -o postgres -g postgres -m 644 "$work/server.crt" /var/lib/postgresql/hiwar-ci.crt
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER SYSTEM SET ssl = on;"
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER SYSTEM SET ssl_cert_file = '/var/lib/postgresql/hiwar-ci.crt';"
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER SYSTEM SET ssl_key_file = '/var/lib/postgresql/hiwar-ci.key';"
sudo systemctl restart postgresql.service
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "CREATE ROLE hiwar_nf LOGIN PASSWORD 'disposable_ci_only';"
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "CREATE DATABASE hiwar_nf OWNER hiwar_nf;"
PGPASSWORD=disposable_ci_only psql 'host=localhost dbname=hiwar_nf user=hiwar_nf sslmode=verify-full sslrootcert=/etc/ssl/certs/ca-certificates.crt' -Atc 'SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid();' | grep -x t
