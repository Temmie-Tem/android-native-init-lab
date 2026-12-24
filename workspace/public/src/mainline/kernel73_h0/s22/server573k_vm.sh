#!/bin/bash
# All guest and loader VMs take the same lock. Only loopback in the VM sandbox.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
n=$src/mainline/kernel73_h0/s22
name=$1
[[ $name == server5-73k || $name == server5-73k-30 ]]
w=$PWD/workspace/private/scratch/$name
mkdir -p "$w"
export TMPDIR=$w TEMP=$w TMP=$w PYTHONDONTWRITEBYTECODE=1
case "$2" in
model)
    [[ $name == server5-73k ]]
    # The immutable input store and retained tools are already present.
    sed -e "s|^c=.*|c=$n/..|" -e 's|-j6|-j4|g' -e '/^python3 .* prepare server5-73/d' \
        -e 's|/scratch/server5-73$|/scratch/server5-73k|' \
        -e '/^mod=/,/^# Only for dummy-virt/{ /^# Only for dummy-virt/!d; }' \
        -e '/^# Reproduce the phone pair/,$d' "$n/server573_meter.sh" > "$w/model.sh"
    exec nice -n 6 bash "$w/model.sh" ;;
loader)
    # Preserve actual linked placement using the 384+896 MiB restart fixture.
    sed -e 's/restart1|stall1|restart2/server5-73k|server5-73k-30/' -e '/^ref=/d' \
        -e 's@/vm.lock@/vm3.lock@' "$src/platform/base_v2/restart_trials/vm.sh" > "$w/entry.sh"
    exec bash "$w/entry.sh" "$name" loader ;;
short|edge)
    [[ $3 =~ ^trial-[a-z0-9-]+$ ]]
    [[ $2 == edge || $name == server5-73k ]]
    sed -e "s/server5-73/$name/g" \
        -e 's@--setenv PYTHONPATH "$harness"@--setenv PYTHONPATH "$harness:$src/mainline/kernel73_h0/s22"@' \
        -e "s@server573_edge.py\" run@server573k_model.py\" run $name@" \
        -e '/> "$out\/qualified.py"$/a\        python3 -B "$src/mainline/kernel73_h0/s22/server573m_probe.py" "$out/qualified.py"' \
        "$n/server573_vm.sh" > "$w/check-$2.sh"
    exec bash "$w/check-$2.sh" "$2" "$3" ;;
*) exit 2 ;;
esac
