#!/bin/bash
# H0 only. The handoff fixtures run one VM at a time under the base vm5 lock.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
src=workspace/public/src/mainline/s20plus_y2q_h0/ct1
p=workspace/private/analysis/s20plus-y2q-ct1-20261224
mkdir "$p"
mkdir "$p/tmp"
export TMPDIR="$PWD/$p/tmp" PYTHONDONTWRITEBYTECODE=1
ln -s "$(realpath -e "${CT1_INPUT:?retained base v1.2 inputs}")" "$p/input"
nice -n 10 python3 -Bu "$src/ct1.py" "$p" prepare >"$p/prepare.log" 2>&1
flock /tmp/claude-1000/s/771088834033/scratchpad/jobs/kbuild.lock \
  nice -n 10 python3 -Bu "$src/ct1.py" "$p" kernel >"$p/kernel.log" 2>&1
nice -n 10 python3 -Bu "$src/collect.py" "$p" "${CT1_DEBIAN:?retained trixie filesystem}" >"$p/collect.log" 2>&1
for speed in fast final; do
    args=()
    if [[ $speed = fast ]]; then args+=(fast); fi
    nice -n 10 python3 -Bu "$src/root.py" "$p" "${CT1_PUBLIC:?operator public key list}" "${args[@]}" >"$p/root-$speed.log" 2>&1
done
nice -n 10 python3 -Bu "$src/ct1.py" "$p" package >"$p/package.log" 2>&1
nice -n 10 python3 -Bu "$src/tests/audit.py" "$p" static >"$p/static.log" 2>&1
