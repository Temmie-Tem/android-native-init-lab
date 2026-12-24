#!/bin/bash
# Rebuild the corrected dummy-virt modules with the previous reviewed helper.
# modules_prepare only. No boot kernel or phone modules are installed.
set -euo pipefail
umask 077
root=$(git rev-parse --show-toplevel)
s=$root/workspace/public/src/mainline/kernel73_h0
w=$root/workspace/private/scratch/restart-trials
mkdir -p "$w"
export TMPDIR=$w TMP=$w TEMP=$w PYTHONDONTWRITEBYTECODE=1
sed -e 's|-j6|-j4|g' -e "s|^c=.*|c=\"$s\"|" -e 's|/scratch/server5-73$|/scratch/restart-trials|' \
    -e '/^mod=/,/^# Only for dummy-virt/{ /^# Only for dummy-virt/!d; }' \
    -e '/^# Reproduce the phone pair/,$d' "$s/s22/server573_meter.sh" >"$w/model.sh"
grep -Fxq 'w=$root/workspace/private/scratch/restart-trials' "$w/model.sh"
nice -n 5 bash "$w/model.sh"
