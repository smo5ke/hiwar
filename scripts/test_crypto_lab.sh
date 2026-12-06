#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
cc=${CC:-cc}
flags=(-std=c11 -Wall -Wextra -Werror -O2 -g)
if [[ ${SANITIZE:-0} == 1 ]]; then flags+=(-fsanitize=address,undefined -fno-omit-frame-pointer -no-pie); fi
"$cc" "${flags[@]}" security/crypto_lab/hiwar_lab.c security/crypto_lab/test_lab.c -o "$build/test_lab" $(pkg-config --cflags --libs openssl)
"$build/test_lab"
