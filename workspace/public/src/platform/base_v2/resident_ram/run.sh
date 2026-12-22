#!/bin/bash
# One isolated, diskless invocation. Expose only the inputs for that experiment.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
w=$PWD/workspace/private/scratch/ram30
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
sandbox=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
    --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$src" "$src" --chdir "$PWD")
if [[ $1 == loader ]]; then
    c=$w/carrier
    gdb=$w/support/gdb-deps/root/usr/bin/gdb-multiarch
    echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $gdb" | sha256sum -c -
    sandbox+=(--ro-bind "$w/qemu" "$PWD/workspace/private/tools/qemu-arm64-10.2.1/root/usr"
        --ro-bind "$w/support/gdb-deps" "$w/support/gdb-deps" --bind "$c" "$c"
        --setenv DEBUGINFOD_URLS "" -- python3 -Bu "$src/mainline/s22plus_canary_h0/loader_entry_vm.py"
        --loader "$c/loader" --gdb "$gdb" --output "$c/entry-tests")
else
    [[ $1 =~ ^vm-[a-z0-9-]+$ && $2 =~ ^[a-z0-9-]+$ && -d $w/$1/keys ]]
    mkdir "$w/$2"
    if [[ $3 == spent ]]; then
        cp "$w/fail-unit/route-consumed.json" "$w/$2/route-consumed.json"
    fi
    for item in Image lean qemu vm-client "$1"; do
        sandbox+=(--ro-bind "$w/$item" "$w/$item")
    done
    sandbox+=(--bind "$w/$2" "$w/$2" -- python3 -Bu "$src/platform/base_v2/resident_ram/exercise.py" "$@")
fi
exec flock -w 3600 /tmp/claude-1000/s/771088834033/scratchpad/vm5.lock timeout -k 10 2400 "${sandbox[@]}"
