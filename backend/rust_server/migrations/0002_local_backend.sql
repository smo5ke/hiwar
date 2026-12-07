-- Additive migration; public foundation remains read-only and never exposes these tables.
CREATE TABLE identities(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created BIGINT NOT NULL);
CREATE TABLE account_sessions(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES identities(id), token_hash TEXT UNIQUE NOT NULL, created BIGINT NOT NULL, expires BIGINT NOT NULL, last_seen BIGINT NOT NULL);
CREATE INDEX account_sessions_owner ON account_sessions(account_id);
CREATE TABLE auth_limits(bucket TEXT PRIMARY KEY, window_start BIGINT NOT NULL, used BIGINT NOT NULL);
CREATE TABLE crypto_devices(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES identities(id), public_key BYTEA UNIQUE NOT NULL, created BIGINT NOT NULL, revoked BIGINT);
CREATE INDEX crypto_devices_owner ON crypto_devices(account_id);
CREATE TABLE device_challenges(id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES identities(id), session_id TEXT NOT NULL REFERENCES account_sessions(id) ON DELETE CASCADE, purpose TEXT NOT NULL CHECK(purpose IN ('enroll','revoke')), target TEXT NOT NULL, approver TEXT, public_key BYTEA NOT NULL, nonce TEXT NOT NULL, expires BIGINT NOT NULL);
CREATE INDEX device_challenges_owner ON device_challenges(account_id);
CREATE TABLE olm_identities(device TEXT PRIMARY KEY REFERENCES crypto_devices(id), curve TEXT UNIQUE NOT NULL, proof TEXT NOT NULL);
CREATE TABLE olm_prekeys(device TEXT NOT NULL REFERENCES olm_identities(device), public_key TEXT PRIMARY KEY, proof TEXT NOT NULL, claimant TEXT REFERENCES crypto_devices(id), claim_id TEXT, created BIGINT NOT NULL, UNIQUE(claimant,claim_id), CHECK((claimant IS NULL) = (claim_id IS NULL)));
CREATE INDEX olm_prekeys_device ON olm_prekeys(device,created);
CREATE TABLE olm_nonces(device TEXT NOT NULL REFERENCES crypto_devices(id), nonce TEXT NOT NULL, expires BIGINT NOT NULL, PRIMARY KEY(device,nonce));
CREATE TABLE olm_queue(seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, delivery TEXT UNIQUE NOT NULL, sender TEXT NOT NULL REFERENCES crypto_devices(id), recipient TEXT NOT NULL REFERENCES crypto_devices(id), mid TEXT NOT NULL, digest TEXT NOT NULL, envelope TEXT, created BIGINT NOT NULL, expires BIGINT NOT NULL, status TEXT NOT NULL CHECK(status IN ('queued','acked','expired','revoked')), UNIQUE(sender,mid), CHECK((status='queued') = (envelope IS NOT NULL)));
CREATE INDEX olm_inbox ON olm_queue(recipient,status,seq);
CREATE INDEX olm_queue_sender ON olm_queue(sender,created);
