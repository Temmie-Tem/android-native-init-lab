#!/bin/bash
# Private OUT from build.py. The imported v1.3 harness locks vm5 per boot or slot batch.
set -eu
umask 077
here=$(dirname "$0")
base=$here/../base_v13
out=$1
shift
export TMPDIR=$(realpath "$out/tmp") PYTHONDONTWRITEBYTECODE=1
rc=0
run() {
    local log=$1 src=$2
    shift 2
    if python3 -Bu "$src" "$out" "$@" >"$out/$log.log" 2>&1; then
        echo "$log complete"
    else
        echo "check=$log value=$? limit=0"
        rc=1
    fi
}
if [ $# = 0 ]; then set -- experiments base slots audit results; fi
for group in "$@"; do
    case "$group" in
    experiments)
        for mode in plan bcm hang lost miss unknown; do run "p-$mode" "$here/tests/vm.py" "$mode"; done ;;
    base)
        bash "$base/check.sh" "$out" ssh steady expire blind noadmit invalid-cap cooled minimum sustained soc-high cell-high adc-hot adc-lost normal crash freeze hot missing p-readback readback-clock p-changed radio wifi-fail || rc=1 ;;
    slots) bash "$base/check.sh" "$out" slots || rc=1 ;;
    receipt) run receipt "$here/tests/receipt.py" ;;
    static) run static "$here/tests/audit.py" static ;;
    audit|results) run "$group" "$here/tests/$group.py" ;;
    *) exit 2 ;;
    esac
done
exit "$rc"
