#!/bin/bash
# Host only. CT1 is the pinned board/ramdisk source. Build only the model kernel.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
src=workspace/public/src/mainline/s20plus_y2q_h0/ct2
old=workspace/private/analysis/s20plus-y2q-ct1-20261224
p=workspace/private/analysis/s20plus-y2q-ct2-20261224
mkdir "$p"
mkdir "$p/tmp"
export TMPDIR="$PWD/$p/tmp" PYTHONDONTWRITEBYTECODE=1
ln -s "$(realpath -e "${CT1_INPUT:?retained v1.2 inputs}")" "$p/input"
for file in /usr/bin/openssl /etc/ssl/openssl.cnf; do
    debugfs -R "dump $file $TMPDIR/${file##*/}" "${CT1_DEBIAN:?retained trixie filesystem}" >>"$p/extract.log" 2>&1
    test -s "$TMPDIR/${file##*/}"
done
flock /tmp/claude-1000/s/771088834033/scratchpad/jobs/kbuild.lock \
  nice -n 10 python3 -Bu "$src/prepare.py" "$p" "$old" >"$p/prepare.log" 2>&1
for speed in fast final; do
    args=()
    if [[ $speed = fast ]]; then args+=(fast); fi
    nice -n 10 python3 -Bu "$src/ct2.py" "$p" "$old" "${CT1_PUBLIC:?enrolled operator public list}" "${args[@]}" >"$p/$speed-root.log" 2>&1
done
nice -n 10 python3 -Bu "$src/ct2.py" "$p" "$old" package >"$p/package.log" 2>&1
nice -n 10 python3 -Bu "$src/tests/audit.py" "$p" static >"$p/static.log" 2>&1
