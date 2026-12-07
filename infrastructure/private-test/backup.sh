#!/usr/bin/env bash
# Synthetic-data rehearsal only. Passphrase file must be outside repo, 0600.
set -euo pipefail
umask 077
[[ $# == 2 ]] || { echo 'Usage: backup.sh ABSOLUTE_PASSPHRASE_FILE ABSOLUTE_NEW_BACKUP.gpg' >&2; exit 2; }
pass=$1; out=$2
[[ "$pass" = /* && "$out" = /* && "$out" = *.gpg && -f "$pass" && ! -L "$pass" && $(stat -c %a "$pass") = 600 ]] || exit 2
[[ $(wc -c < "$pass") = 65 ]] && grep -Eq '^[0-9a-f]{64}$' "$pass" || exit 2
[[ ! -e "$out" && ! -L "$out" ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
tmp=$(mktemp -- "${out}.partial.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
# Stream the custom-format dump; no plaintext backup on the host filesystem.
docker compose exec -T db pg_dump -U hiwar_admin -d hiwar --format=custom --no-owner --no-privileges \
    | gpg --batch --no-tty --pinentry-mode loopback --passphrase-file "$pass" --cipher-algo AES256 --symmetric --output - > "$tmp"
gpg --batch --no-tty --pinentry-mode loopback --passphrase-file "$pass" --decrypt "$tmp" > /dev/null
# Atomic no-overwrite publication in the same directory.
ln -- "$tmp" "$out"
printf '%s\n' 'Encrypted backup created; restore rehearsal required.'
