#!/bin/bash
# Standalone CPU-entry test. Run only the repository's unmodified loader_entry_vm.py.
set -eu
umask 077
root=$(git rev-parse --show-toplevel)
src=$root/workspace/public/src
private=$root/workspace/private
tools=$root/../android-native-init-lab-honey/workspace/private/scratch/ram30
g=$tools/support/gdb-deps/root/usr/bin/gdb-multiarch
q=$tools/qemu
out=$private/scratch/move73/s22/carrier
if [[ ${KERNEL73_COMPARE30:-0} == 1 ]]; then out=$private/scratch/server473/s22/carrier; fi
echo "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039  $g" | sha256sum -c -
echo "15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e  $q/bin/qemu-system-aarch64" | sha256sum -c -
git diff --exit-code HEAD -- "$src/mainline/s22plus_canary_h0/loader_entry_vm.py"
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm3.lock
flock -w 1200 9
exec nice -n 15 timeout -k 10 180 bwrap --unshare-all --new-session --die-with-parent \
    --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin --symlink usr/sbin /sbin --dev /dev --proc /proc --tmpfs /tmp \
    --ro-bind "$src/scripts/analysis" "$src/scripts/analysis" \
    --ro-bind "$src/mainline/s22plus_canary_h0" "$src/mainline/s22plus_canary_h0" \
    --ro-bind "$q" "$private/tools/qemu-arm64-10.2.1/root/usr" --ro-bind "$g" /gdb-multiarch \
    --bind "$out" "$out" --ro-bind "$out/loader" "$out/loader" --chdir "$root" \
    --setenv DEBUGINFOD_URLS "" -- python3 -Bu "$src/mainline/s22plus_canary_h0/loader_entry_vm.py" \
    --loader "$out/loader" --gdb /gdb-multiarch --output "$out/entry-tests"
