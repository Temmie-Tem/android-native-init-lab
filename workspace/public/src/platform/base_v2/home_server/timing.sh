#!/bin/bash
# Equivalent to the server4/5 short harnesses with the shared vm7 lock.
# Run from worktree root. No NIC leaves the isolated namespace.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
p=$PWD/workspace/private
w=$p/scratch/$1
case "$1/$2" in
    server4/short) cores=0,1,3,6,8,10 ;;
    server5/short|server5/floor) cores=2,4,5,7,9,11 ;;
    *) exit 2 ;;
esac
[[ $3 =~ ^trial-[a-z0-9-]+$ && ${VM7_LOCK:?} = /*/vm7.lock && -f $VM7_LOCK ]]
test "$(python3 -Bc 'import os; print(os.nice(0))')" = 0
d=$w/$3
mkdir "$d"
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
box=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
     --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
     --dev /dev --proc /proc --ro-bind "$src" "$src" --chdir "$PWD")
for f in Image lean vm-client; do box+=(--ro-bind "$w/$f" "$w/$f"); done
if [[ $1 == server5 ]]; then box+=(--ro-bind "$w/model" "$w/model"); fi
box+=(--ro-bind "$w/capped/vm-$2" "$w/vm-$2"
      --ro-bind "$p/tools/qemu-arm64-10.2.1/root/usr" "$w/qemu"
      --bind "$d" "$d" --setenv TMPDIR "$d" --setenv TMP "$d" --setenv TEMP "$d" --
      python3 -Bu "$src/platform/base_v2/resident_ram/${1}_vm.py" "$2" "$3")
exec 9<"$VM7_LOCK"
flock -w 2400 9
echo "vm7 acquired $1 $2"
exec taskset -c "$cores" timeout -k 10 540 "${box[@]}"
