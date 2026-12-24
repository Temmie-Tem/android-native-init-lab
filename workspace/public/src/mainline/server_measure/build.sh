#!/bin/bash
set -euo pipefail
umask 077
root=$(git rev-parse --show-toplevel)
out=$root/workspace/private/outputs/idle73
mkdir -p "$out"
nice -n 15 aarch64-linux-gnu-gcc -std=c11 -static -Os -s -Wall -Wextra -Werror \
    "$(dirname "$0")/sample.c" -o "$out/sample"
file "$out/sample"
sha256sum "$out/sample"
