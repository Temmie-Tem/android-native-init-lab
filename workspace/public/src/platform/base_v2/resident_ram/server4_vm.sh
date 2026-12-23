#!/bin/bash
# H0 only. No block devices, host network or physical transports.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
p=$PWD/workspace/private
w=$p/scratch/server4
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
short|long|hot|stale|control)
    [[ $2 =~ ^trial-[a-z0-9-]+$ ]]
    mkdir "$w/$2"
    image=Image
    fixture=$1
    if [[ $1 == control ]]; then
        image=Image3
        fixture=short
        # Extract the original Image only. The instrumented short ramdisk
        # and the VM hardware must stay identical across the two kernels.
        if [[ ! -f $w/$image ]]; then
            python3 -B - "$p/outputs/server3/boot.img" "$w/$image" <<'PY'
from pathlib import Path
import hashlib, sys
src, out = map(Path, sys.argv[1:])
data = src.read_bytes()
if hashlib.sha256(data).hexdigest() != '6521c5b56458c869a8630da489c30d8e133331b7948d6cad979bf83138963f43':
    raise ValueError('server3 input changed')
start = data.index(bytes.fromhex('28b52ffd')) - 44388352
with out.open('xb') as dest:
    dest.write(data[start:start+44243456])
PY
        fi
        echo "dce03b6f3117117113372abd2bd83f5408dbd6acc9339798b10b49ea4c10a130  $w/$image" | sha256sum -c --quiet
    fi
    for f in lean vm-client; do box+=(--ro-bind "$w/$f" "$w/$f"); done
    box+=(--ro-bind "$w/$image" "$w/Image" --ro-bind "$w/capped/vm-$fixture" "$w/vm-$1")
    limit=540
    if [[ $1 == long ]]; then limit=2130; fi
    box+=(--ro-bind "$old/qemu" "$w/qemu" --bind "$w/$2" "$w/$2" -- python3 -Bu)
    if [[ $1 == hot || $1 == stale ]]; then
        limit=240
        box+=("$src/platform/base_v2/resident_ram/server4_hot.py" "$2" "$1")
    else
        box+=("$src/platform/base_v2/resident_ram/server4_vm.py" "$1" "$2")
    fi
    ;;
*) exit 2;;
esac
slot=vm
if [[ $1 == long ]]; then slot=vm3; fi
exec 9<"/tmp/claude-1000/s/771088834033/scratchpad/$slot.lock"
flock -w 2400 9
echo "$slot acquired"
# One logical CPU from each of the host's six physical performance cores.
exec taskset -c 0,1,3,6,8,10 timeout -k 10 "$limit" "${box[@]}"
