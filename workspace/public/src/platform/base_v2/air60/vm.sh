#!/bin/bash
# H0 only. Loopback inside the new namespace. No block devices, physical
# transports, host processes or active owner folders are passed through.
set -euo pipefail
umask 077
p=$PWD/workspace/private
s=$PWD/workspace/public/src
w=$p/scratch/air60
r=$p/scratch/ram30
n=$s/platform/base_v2/air60
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
box=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
     --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
     --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$s" "$s" --chdir "$PWD")
case "$1" in
short|floor|continuous)
    [[ "$2" =~ ^trial-[a-z0-9-]+$ ]]
    mkdir "$w/$2"
    for f in Image lean vm-client model "capped/vm-$1"; do box+=(--ro-bind "$w/$f" "$w/$f"); done
    box+=(--ro-bind "$r/qemu" "$w/qemu" --bind "$w/$2" "$w/$2" --
          python3 -Bu "$n/air_vm.py" "$1" "$2")
    ;;
loader)
    c=$w/carrier
    g=$r/support/gdb-deps
    echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $g/root/usr/bin/gdb-multiarch" | sha256sum -c -
    test ! -e "$c/entry.py"
    sed "s/'-m','3G'/'-m','1792M'/" "$s/mainline/s22plus_canary_h0/loader_entry_vm.py" > "$c/entry.py"
    grep -q "'-m','1792M'" "$c/entry.py"
    box+=(--ro-bind "$r/qemu" "$p/tools/qemu-arm64-10.2.1/root/usr"
          --ro-bind "$g" "$g" --bind "$c" "$c" --setenv DEBUGINFOD_URLS ""
          --setenv PYTHONPATH "$s/mainline/s22plus_canary_h0" --
          python3 -Bu "$c/entry.py" --loader "$c/loader" --gdb "$g/root/usr/bin/gdb-multiarch" --output "$c/entry-tests")
    ;;
*) exit 2;;
esac
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm.lock
flock -w 1200 9
echo "VM lock acquired"
exec nice -n 5 timeout -k 8 485 "${box[@]}"
