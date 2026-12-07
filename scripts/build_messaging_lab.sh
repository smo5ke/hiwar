#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# == 1 ]] || { echo 'usage: build_messaging_lab.sh /absolute/output.so'; exit 2; }
cc -std=c11 -Wall -Wextra -Werror -O2 -fPIC -shared security/messaging_lab/hpke.c -o "$1" $(pkg-config --cflags --libs openssl)
