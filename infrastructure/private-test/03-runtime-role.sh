#!/usr/bin/env bash
# PostgreSQL entrypoint invokes or sources this on first database initialization.
# Subshell prevents altering the entrypoint's environment when sourced.
(
    set -euo pipefail
    runtime_password=$(cat /run/secrets/db_runtime_password)
    [[ "$runtime_password" =~ ^[a-f0-9]{64}$ ]] || exit 1
    export HIWAR_RUNTIME_SECRET="$runtime_password"
    psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v ON_ERROR_STOP=1 <<'SQL'
\getenv runtime_password HIWAR_RUNTIME_SECRET
BEGIN;
CREATE ROLE hiwar_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'runtime_password';
REVOKE ALL ON DATABASE hiwar FROM PUBLIC;
GRANT CONNECT ON DATABASE hiwar TO hiwar_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO hiwar_runtime;
GRANT SELECT ON TABLE public.hiwar_schema_metadata TO hiwar_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.identities, public.account_sessions,
    public.auth_limits, public.crypto_devices, public.device_challenges, public.olm_identities,
    public.olm_prekeys, public.olm_nonces, public.olm_queue TO hiwar_runtime;
GRANT USAGE, SELECT ON SEQUENCE public.olm_queue_seq_seq TO hiwar_runtime;
COMMIT;
SQL
)
