#!/bin/bash
# Diskless, no forwarded hardware. Use a private netns even for loopback.
set -eu
umask 077
h="$PWD/workspace/private/outputs/${LOAD72_HOME:=bv2-load72}"
export LOAD72_HOME
src="$PWD/workspace/public/src"
export OUTER_NET="$(readlink /proc/self/ns/net)" PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
export PYTHONPATH="$h/lean:$src:$src/scripts/revalidation:$src/scripts/host_tools"
runner=station_vm_run.py
if [ "$1" = entry ]; then runner=package_study.py; fi
exec flock -w 3600 /tmp/claude-1000/s/771088834033/scratchpad/vm2.lock \
    bwrap --unshare-all --new-session --die-with-parent --ro-bind /usr /usr --ro-bind /etc /etc \
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin \
    --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$PWD" "$PWD" --bind "$h" "$h" --chdir "$PWD" -- \
    python3 -B "$src/platform/load72_h0/$runner" "$@"
