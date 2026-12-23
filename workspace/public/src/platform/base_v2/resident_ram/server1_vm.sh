#!/bin/bash
# Host-only fixtures with a bounded lifetime and a loopback-only network.
set -euo pipefail
umask 077
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
src=$PWD/workspace/public/src
w=$PWD/workspace/private/scratch/server1
old=$PWD/workspace/private/scratch/ram30
box=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
    --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$src" "$src" --chdir "$PWD")
if [[ $1 == loader ]]; then
    c=$w/carrier
    gdb=$old/support/gdb-deps/root/usr/bin/gdb-multiarch
    echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $gdb" | sha256sum -c -
    box+=(--ro-bind "$old/qemu" "$PWD/workspace/private/tools/qemu-arm64-10.2.1/root/usr"
        --ro-bind "$old/support/gdb-deps" "$old/support/gdb-deps" --bind "$c" "$c"
        --setenv DEBUGINFOD_URLS "" -- python3 -Bu "$src/mainline/s22plus_canary_h0/loader_entry_vm.py"
        --loader "$c/loader" --gdb "$gdb" --output "$c/entry-tests")
    limit=180
else
    [[ $1 =~ ^vm-(final|http|stress|denied)$ && $2 =~ ^[a-z0-9-]+$ && -d $w/$1/keys ]]
    mkdir "$w/$2"
    for item in Image lean vm-client "$1"; do
        box+=(--ro-bind "$w/$item" "$w/$item")
    done
    box+=(--ro-bind "$old/qemu" "$w/qemu" --bind "$w/$2" "$w/$2" --
        python3 -Bu "$src/platform/base_v2/resident_ram/server1_vm.py" "$@")
    limit=300
    if [[ $3 == normal ]]; then limit=2130; fi
fi
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm5.lock
flock -w 300 9
exec taskset -c 0-11 timeout -k 10 "$limit" "${box[@]}"
