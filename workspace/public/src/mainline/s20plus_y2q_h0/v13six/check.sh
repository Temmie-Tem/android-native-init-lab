#!/bin/bash
# OUT SHORT HALF OPS RAW [steps...]. Fresh OUT from six.py, absolute paths.
# Test inputs as for base_v13. H/debs-20261224, F/pool.json, ARM openssl
# in OUT/tmp (or DISK for a read-only debugfs extraction). No external peers.
set -eu
umask 077
here=$(dirname "$0")
base=$here/../base_v13
out=$1
short=$2
half=$3
ops=$4
raw=$5
shift 5
export TMPDIR=$(realpath "$out/tmp") PYTHONDONTWRITEBYTECODE=1
if test -f "$out/power-profile"; then
    echo 'check=power value=alternative limit=off' >&2
    exit 2
fi
if test "$#" = 0; then set -- static soak host controls slots audit results receipt; fi
for mode in "$@"; do
    case "$mode" in
    host) python3 -Bu "$here/host.py" "$out" "$short" "$half" "$ops" "$raw" >"$out/host.log" 2>&1 ;;
    soak)
        if ! test -s "$TMPDIR/openssl"; then
            debugfs -R "dump /usr/bin/openssl $TMPDIR/openssl" "${DISK:?}" >"$out/extract.log" 2>&1
        fi
        python3 -Bu "$here/soak.py" "$out" soak >"$out/tls-soak.log" 2>&1 ;;
    controls)
        python3 -Bu "$here/control.py" "$out" cooled >"$out/test-cooled.log" 2>&1
        bash "$base/check.sh" "$out" ssh blind noadmit invalid-cap soc-high cell-high expire minimum sustained adc-hot adc-lost normal crash freeze hot missing p-readback readback-clock p-changed radio wifi-fail ;;
    static|slots|audit) bash "$base/check.sh" "$out" "$mode" ;;
    results|receipt) python3 -Bu "$here/$mode.py" "$out" >"$out/$mode.log" 2>&1 ;;
    *) echo "check=step value=$mode limit=known" >&2; exit 2 ;;
    esac
    echo "$mode OK"
done
