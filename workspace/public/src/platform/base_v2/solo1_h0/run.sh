#!/bin/bash
# Only the dummy-virt image, without a disk, host network, physical devices or live imports.
set -eu
umask 077
r=$(git rev-parse --show-toplevel)
p=$r/workspace/private
src=$r/workspace/public/src
w=$p/scratch/solo1-h0
ref=$p/scratch/move73/s22
q=$(realpath "$r/../android-native-init-lab-honey/workspace/private/scratch/ram30/qemu")
case "$1" in ideal|silent|time|limit|offline|lost|expired) ;; *) exit 2;; esac
[[ $2 =~ ^[a-z0-9-]+$ ]]
out=$w/$2
mkdir "$out"
export TMPDIR=$out TMP=$out TEMP=$out PYTHONDONTWRITEBYTECODE=1
export OUTER_NET=$(readlink /proc/self/ns/net)
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm.lock
flock -w 1500 9
exec nice -n 6 timeout -k 5 560 bwrap --unshare-all --new-session --die-with-parent \
    --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin --symlink usr/sbin /sbin --dev /dev --proc /proc \
    --ro-bind "$src" "$src" --chdir "$r" --ro-bind "$q" "$w/qemu" \
    --ro-bind "$ref/Image" "$w/Image" --ro-bind "$ref/vm-client" "$w/vm-client" \
    --ro-bind "$ref/model" "$w/model" --ro-bind "$src/scripts/revalidation" "$w/lean" \
    --ro-bind "$w/vm-trial" "$w/vm-trial" --bind "$out" "$out" \
    --setenv PYTHONPATH "$src/platform/base_v2/resident_ram" -- \
    python3 -Bu "$src/platform/base_v2/solo1_h0/guest.py" "$1" "$2"
