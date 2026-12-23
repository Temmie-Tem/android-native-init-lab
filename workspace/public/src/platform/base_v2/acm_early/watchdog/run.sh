#!/bin/bash
# From the worktree root with a new output label and a public VM fixture.
set -euo pipefail
umask 077
[[ $1 =~ ^vm[0-9]+$ && $2 =~ ^[a-z0-9-]+$ ]]
src=$PWD/workspace/public/src
home=$PWD/workspace/private/outputs/s22plus-early-wdt-h0-20261223
if [[ ${BV2_ARMED_FINISH:-0} == 1 ]]; then
    home=$PWD/workspace/private/outputs/s22plus-armed-finish-h0-20261223
fi
qemu=$(realpath "$PWD/../android-native-init-lab/workspace/private/tools/qemu-arm64-10.2.1/root")
dest=$home/$2
mkdir "$dest"
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
exec flock -w 3600 /tmp/claude-1000/s/771088834033/scratchpad/vm3.lock \
    timeout -k 8 950 bwrap --unshare-all --new-session --die-with-parent \
    --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin --symlink usr/sbin /sbin --proc /proc --dev /dev --tmpfs /tmp \
    --ro-bind "$src" "$src" --ro-bind "$home/$1" "$home/$1" --ro-bind "$qemu" /qemu \
    --bind "$dest" "$dest" --chdir "$PWD" -- \
    python3 -Bu "$src/platform/base_v2/acm_early/watchdog/exercise.py" "$@"
