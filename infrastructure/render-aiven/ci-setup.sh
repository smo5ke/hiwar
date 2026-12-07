#!/usr/bin/env bash
# Only the isolated GitHub-hosted disposable runner.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 1
cd "$(dirname "$0")/../.."
bash infrastructure/northflank/ci-postgres-tls.sh
sudo install -d -m 0755 /etc/secrets
sudo install -o "$(id -u)" -g "$(id -g)" -m 0600 /usr/local/share/ca-certificates/hiwar-ci.crt /etc/secrets/aiven-ca.pem
sudo install -o "$(id -u)" -g "$(id -g)" -m 0600 /dev/null /etc/secrets/hiwar-db-url
sudo install -o "$(id -u)" -g "$(id -g)" -m 0600 /dev/null /etc/secrets/hiwar-pilot-digest
printf '%s' 'postgres://hiwar_nf:disposable_ci_only@localhost:5432/hiwar_nf?sslmode=require' > /etc/secrets/hiwar-db-url
