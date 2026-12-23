#!/bin/bash
# Run from the worktree root. No external interfaces or host devices.
set -euo pipefail
umask 077
src="$PWD/workspace/public/src"
w="$PWD/workspace/private/diskroot"
trial=$(mktemp -d "$w/station-XXXXXXXX")
echo "$trial"
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
[[ ${VM7_LOCK:?set the private vm7 lock} = /*/vm7.lock && -f $VM7_LOCK ]]
exec flock -w 3600 "$VM7_LOCK" \
  timeout -k 10 535 taskset -c 0,1,3,6,8,10,12,13 bwrap --unshare-all --new-session --die-with-parent \
  --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --symlink usr/bin /bin --symlink usr/sbin /sbin --dev /dev --proc /proc --tmpfs /tmp \
  --ro-bind "$src" "$src" --ro-bind "$w/lean" "$w/lean" --ro-bind "$w/vm-short" "$w/vm-short" \
  --ro-bind "$w/Image" "$w/Image" --ro-bind "$w/vm-client" "$w/vm-client" \
  --ro-bind "$PWD/workspace/private/tools/qemu-arm64-10.2.1/root/usr" "$w/qemu" \
  --bind "$trial" "$w/station-test" --chdir "$PWD" -- python3 -Bu "$src/platform/base_v2/diskroot/station_vm.py" run
