#!/usr/bin/env bash
# Only in the separate synthetic-data private stack. Never restore over live DB.
set -euo pipefail
umask 077
[[ $# == 2 ]] || exit 2
pass=$1; archive=$2
[[ "$pass" = /* && "$archive" = /* && -f "$pass" && ! -L "$pass" && $(stat -c %a "$pass") = 600 && -f "$archive" && ! -L "$archive" ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# Validate authentication before creating a fresh database. No existing database overwritten.
gpg --batch --no-tty --pinentry-mode loopback --passphrase-file "$pass" --decrypt "$archive" > /dev/null
name="hiwar_restore_$(openssl rand -hex 8)"
docker compose exec -T db createdb -U hiwar_admin -T template0 "$name" >&2
docker compose exec -T db psql -U hiwar_admin -d postgres -v ON_ERROR_STOP=1 -c "REVOKE ALL ON DATABASE $name FROM PUBLIC;" >&2
gpg --batch --no-tty --pinentry-mode loopback --passphrase-file "$pass" --decrypt "$archive" \
    | docker compose exec -T db pg_restore -U hiwar_admin --dbname="$name" --exit-on-error --single-transaction --no-owner --no-privileges >&2
# Invalidate restored login sessions. This database is never connected to the API.
docker compose exec -T db psql -U hiwar_admin -d "$name" -v ON_ERROR_STOP=1 -c 'DELETE FROM account_sessions;' >&2
docker compose exec -T db psql -U hiwar_admin -d "$name" -v ON_ERROR_STOP=1 -At -c 'SELECT count(*) FROM identities;' >&2
printf '%s\n' "$name"
