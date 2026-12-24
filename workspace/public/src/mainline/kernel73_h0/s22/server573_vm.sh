#!/bin/bash
# Offline only. Retain the known server5 models, placing no real secrets in a VM.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
p=$PWD/workspace/private
old=$p/scratch/ram30
w=$p/scratch/server5-73
ref=$(realpath "$PWD/../android-native-init-lab-superspeed/workspace/private/scratch/move73/s22")
harness=$src/platform/base_v2/resident_ram
cpus=2,4,5,7,9,11
if [[ $1 == long && ${2:-} == trial-hour-cores ]]; then
    # Reproduce the alternate non-SMT host comparison.
    cpus=12,13,14,15,18,19
fi
export TMPDIR="$w" TMP="$w" TEMP="$w" PYTHONDONTWRITEBYTECODE=1
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
box=(bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc
     --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
     --dev /dev --proc /proc --ro-bind "$src" "$src" --chdir "$PWD")
case "$1" in
loader)
    c=$w/carrier
    g=$old/support/gdb-deps
    echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $g/root/usr/bin/gdb-multiarch" | sha256sum -c -
    tools=$src/mainline/s22plus_canary_h0
    sed "s/'-m','3G'/'-m','1792M'/" "$tools/loader_entry_vm.py" > "$c/entry.py"
    grep -q "'-m','1792M'" "$c/entry.py"
    box+=(--ro-bind "$old/qemu" "$p/tools/qemu-arm64-10.2.1/root/usr"
          --ro-bind "$g" "$g" --bind "$c" "$c" --setenv DEBUGINFOD_URLS ""
          --setenv PYTHONPATH "$tools" --setenv TMPDIR "$c" --
          python3 -Bu "$c/entry.py" --loader "$c/loader" --gdb "$g/root/usr/bin/gdb-multiarch" --output "$c/entry-tests")
    limit=180
    ;;
short|home|floor|edge|long)
    [[ $2 =~ ^trial-[a-z0-9-]+$ ]]
    out=$w/$2
    mkdir "$out"
    peers=$ref
    if [[ $1 == long ]]; then peers=$w/hour/s22; fi
    for f in vm-client model; do box+=(--ro-bind "$peers/$f" "$w/$f"); done
    for f in Image lean; do box+=(--ro-bind "$ref/$f" "$w/$f"); done
    echo "796148ea726573859ebfb1d587c11112b2da325efcc17a825de1a28614c5a670  $ref/Image" | sha256sum -c -
    case "$1" in
    short) hash=419ff055852f56b3dee528086d2cecc564e7c4f84953cbdf56849e62c2e31434;;
    home) hash=19a74160b493ef071e972734a71c236488a2cb79ff51881a6330400da12f902a;;
    floor) hash=83db065aee0d48938ea9f4932adab7cf8d308752fc41dcebb20be876661859c3;;
    esac
    box+=(--ro-bind "$old/qemu" "$w/qemu" --bind "$out" "$out" --setenv TMPDIR "$out"
          --setenv PYTHONPATH "$harness")
    if [[ $1 == edge ]]; then
        box+=(--ro-bind "$w/edge" "$w/edge" -- python3 -Bu "$src/mainline/kernel73_h0/s22/server573_edge.py" run "$2")
    else
        if [[ $1 == long ]]; then
            test -s "$w/vm-long/public.sha256"
        else
            echo "$hash  $ref/capped/vm-$1/init.cpio.zst" | sha256sum -c -
        fi
        if [[ ! -d "$w/vm-$1" ]]; then
            nice -n 5 python3 -B "$src/mainline/kernel73_h0/s22/server573_model.py" "$ref" "$w" "$1"
        fi
        # Match the chosen host CPU set and nice policy. Preserve the
        # model's eight vCPUs and every guest timing check.
        sed -e "s/server5.paths('server5')/server5.paths('server5-73')/" \
            -e "s/{2,4,5,7,9,11}/{$cpus}/" \
            -e 's/os.PRIO_PROCESS,0)==0/os.PRIO_PROCESS,0)>0/' \
            -e 's/normal priority/lowered priority/' "$harness/server5_vm.py" > "$out/qualified.py"
        box+=(--ro-bind "$w/vm-$1" "$w/vm-$1" -- python3 -Bu "$out/qualified.py" "$1" "$2")
    fi
    limit=550
    if [[ $1 == long ]]; then limit=3880; fi
    ;;
*) exit 2;;
esac
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm3.lock
flock -w 2200 9
echo "acquired vm3"
exec nice -n 5 taskset -c "$cpus" timeout -k 10 "$limit" "${box[@]}"
