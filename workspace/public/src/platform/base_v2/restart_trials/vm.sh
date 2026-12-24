#!/bin/bash
# Only emulated devices. Namespace owns exactly loopback, no peer on the host.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
p=$PWD/workspace/private
ref=$(realpath "$PWD/../android-native-init-lab-superspeed/workspace/private/scratch/move73/s22")
case "$1" in restart1|stall1|restart2) ;; *) exit 2;; esac
name=$1
w=$p/scratch/$name
old=$p/scratch/ram30
export TMPDIR="$w" TMP="$w" TEMP="$w" PYTHONDONTWRITEBYTECODE=1
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
box=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
    --dev /dev --proc /proc --ro-bind "$src" "$src" --chdir "$PWD")
if [[ $2 == loader ]]; then
    c=$w/carrier
    g=$old/support/gdb-deps
    echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $g/root/usr/bin/gdb-multiarch" | sha256sum -c -
    tools=$src/mainline/s22plus_canary_h0
    # Give the linked destination and source real RAM without allocating
    # the hole below them. Blank pflash enables the virt DIMM controller.
    # The original loader sets the CPU entry point, never the flash.
    truncate -s 4096 "$c/blank"
    sed "s@'-m','3G'@'-m','384M,slots=1,maxmem=1280M','-bios',str(loader.parent/'blank'),'-object','memory-backend-ram,id=dst,size=896M','-device',f'pc-dimm,memdev=dst,addr={source}'@" \
        "$tools/loader_entry_vm.py" > "$c/entry.py"
    grep -q "maxmem=1280M" "$c/entry.py"
    box+=(--ro-bind "$old/qemu" "$p/tools/qemu-arm64-10.2.1/root/usr"
          --ro-bind "$g" "$g" --bind "$c" "$c" --setenv DEBUGINFOD_URLS ""
          --setenv PYTHONPATH "$tools" --setenv TMPDIR "$c" --
          python3 -Bu "$c/entry.py" --loader "$c/loader" --gdb "$g/root/usr/bin/gdb-multiarch" --output "$c/entry-tests")
    limit=180
else
    [[ $3 =~ ^trial-[a-z0-9-]+$ ]]
    out=$w/$3
    mkdir "$out"
    for f in Image vm-client model; do box+=(--ro-bind "$ref/$f" "$w/$f"); done
    box+=(--ro-bind "$src/scripts/revalidation" "$w/lean" --ro-bind "$old/qemu" "$w/qemu"
          --ro-bind "$w/vm-trial" "$w/vm-trial" --bind "$out" "$out" --setenv TMPDIR "$out"
          --setenv PYTHONPATH "$src/platform/base_v2/resident_ram" --
          python3 -Bu "$src/platform/base_v2/restart_trials/vm.py" "$name" "$2" "$3")
    limit=540
fi
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm.lock
flock -w 2200 9
echo "acquired shared VM lock"
exec nice -n 6 timeout -k 8 "$limit" "${box[@]}"
