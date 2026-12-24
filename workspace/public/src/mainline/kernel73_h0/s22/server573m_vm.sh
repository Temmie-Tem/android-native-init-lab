#!/bin/bash
# Adapt only the paths and PC observer in the locked, no-network 7.3.11 suite.
set -euo pipefail
umask 077
src=$PWD/workspace/public/src
n=$src/mainline/kernel73_h0/s22
w=$PWD/workspace/private/scratch/server5-73m
mkdir -p "$w"
export TMPDIR=$w TEMP=$w TMP=$w PYTHONDONTWRITEBYTECODE=1
case "$1" in
    model)
        sed 's|/scratch/restart-trials|/scratch/server5-73m|g' \
            "$src/platform/base_v2/restart_trials/model.sh" > "$w/model-prepare.sh"
        bash "$w/model-prepare.sh"
        exec python3 -Bu "$n/server573m.py" model ;;
    loader) mode=loader ;;
    short|burst)
        mode=short
        test -s "$w/vm-$1/public.sha256"
        [[ $2 =~ ^trial-$1-[a-z0-9-]+$ ]] ;;
    *) exit 2 ;;
esac
script="$w/run-$1.sh"
sed -e 's/server5-73/server5-73m/g' \
    -e 's@--setenv PYTHONPATH "$harness"@--setenv PYTHONPATH "$harness:$src/mainline/kernel73_h0/s22"@' \
    -e "s|--ro-bind \"\$w/vm-\$1\"|--ro-bind \"\$w/vm-$1\"|" \
    -e '/> "\$out\/qualified.py"$/a\        python3 -B "$src/mainline/kernel73_h0/s22/server573m_probe.py" "$out/qualified.py"' \
    "$n/server573_vm.sh" > "$script"
grep -Fxq 'w=$p/scratch/server5-73m' "$script"
exec bash "$script" "$mode" "${2:-}"
