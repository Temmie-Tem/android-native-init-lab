#!/bin/bash
# From the repository root, run with "normal", "missing" or "deny" and a new trial name.
set -eu
umask 077
a=workspace/public/src/platform/base_v2/acm_early
o=workspace/private/outputs/s22plus-bv2-acm-early-20261219
export OUTER_NET
OUTER_NET=$(readlink /proc/self/ns/net)
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
src="$PWD/workspace/public/src"
export PYTHONPATH="$src:$src/scripts/revalidation:$src/scripts/host_tools"
exec nice -n 19 ionice -c3 taskset -c 0-7 bwrap --unshare-all --new-session --die-with-parent \
    --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --symlink usr/bin /bin --symlink usr/sbin /sbin --proc /proc --dev /dev --tmpfs /tmp \
    --ro-bind "$PWD" "$PWD" --bind "$PWD/$o" "$PWD/$o" --chdir "$PWD" -- \
    bash -ec 'python3 -B "$1/vm.py" "$2" "$3" && python3 -B "$1/check.py" "$3"' _ "$a" "$1" "$2"
