#!/bin/bash
# H0 only. No block devices, host network or physical transports.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
p=$PWD/workspace/private
name=${SERVER5_NAME:-server5}
[[ $name =~ ^server5(-[a-z0-9]+)?$ ]]
w=$p/scratch/$name
old=$p/scratch/ram30
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
box=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
     --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
     --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$src" "$src" --chdir "$PWD")
case "$1" in
loader)
    c=$w/carrier
    g=$old/support/gdb-deps
    echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $g/root/usr/bin/gdb-multiarch" | sha256sum -c -
    limit=180
    box+=(--ro-bind "$old/qemu" "$p/tools/qemu-arm64-10.2.1/root/usr"
          --ro-bind "$g" "$g" --bind "$c" "$c" --setenv DEBUGINFOD_URLS "" --
          python3 -Bu "$src/mainline/s22plus_canary_h0/loader_entry_vm.py"
          --loader "$c/loader" --gdb "$g/root/usr/bin/gdb-multiarch" --output "$c/entry-tests")
    ;;
long|short|floor|home)
    [[ $2 =~ ^trial-[a-z0-9-]+$ ]]
    mkdir "$w/$2"
    for f in Image lean vm-client model; do box+=(--ro-bind "$w/$f" "$w/$f"); done
    box+=(--ro-bind "$w/capped/vm-$1" "$w/vm-$1" --ro-bind "$old/qemu" "$w/qemu"
          --bind "$w/$2" "$w/$2" -- python3 -Bu
          "$src/platform/base_v2/resident_ram/server5_vm.py" "$1" "$2")
    limit=540
    if [[ $1 == long ]]; then limit=3880; fi
    ;;
*) exit 2;;
esac
slot=vm
if [[ $1 == long ]]; then slot=vm3; fi
exec 9<"/tmp/claude-1000/s/771088834033/scratchpad/$slot.lock"
flock -w 2400 9
echo "$slot acquired"
# One logical CPU from each of the host's six physical performance cores.
exec taskset -c 2,4,5,7,9,11 timeout -k 10 "$limit" "${box[@]}"
