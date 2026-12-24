#!/bin/bash
# Fresh model identities. Keep the real server keys out of all VM fixtures.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
suite=$src/mainline/kernel73_h0/s22
export H=$PWD/workspace/private S=$src/platform/base_v2/resident_ram
w=$H/scratch/server5-73
export TMPDIR=$w TEMP=$w TMP=$w D=$w/hour PYTHONDONTWRITEBYTECODE=1
unset KERNEL73_COMPARE30
dir=$D/s22
mkdir -p "$dir"
python3 -Bu "$suite/root.py" prepare
mkdir "$dir/kbuild" "$dir/vm-modules"
cp "$w"/modules/{*.ko,pc-power/*.ko,network/modules/*.ko} "$dir/kbuild/"
cp "$w"/prep/src/lab/model/*.ko "$dir/vm-modules/"
python3 -Bu "$suite/root.py" long
mv "$dir/capped/vm-long" "$w/vm-long"
