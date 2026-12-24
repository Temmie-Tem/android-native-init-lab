#!/bin/bash
# H0 only. Execute from the repo root with private mirror directories H and F.
# Diskless fixtures need H/debs-20261224, F/pool.json and a pinned ARM
# OpenSSL under OUT/tmp, or a retained read-only DISK for debugfs.
# Use SHORT host HALF PRIVATE_LOG_ROOT PUBLIC_OPERATORS DONOR for paired checks.
# Every VM, including each loader batch, acquires the same slot.
set -eu
umask 077
tests=$(dirname "$0")/tests
out=$1
shift
export TMPDIR=$(realpath "$out/tmp") PYTHONDONTWRITEBYTECODE=1
run() {
    local logfile=$1 module=$2
    shift 2
    local rc=0
    python3 -B "$tests/$module.py" "$out" "$@" >"$out/$logfile.log" 2>&1 || rc=$?
    if [ "$rc" = 0 ]; then
        echo "$logfile complete"
    else
        echo "check=$logfile value=$rc limit=0"
        failed=1
    fi
}
failed=0
if [ "${1:-}" = host ]; then
    shift
    run host host "$@"
    exit "$failed"
fi
if [ "$#" -eq 0 ]; then
    case "$(cat "$out/duration")" in
        552) set -- tls-full ssh normal hot missing p-readback readback-clock p-changed crash freeze radio wifi-fail tls-offline tls-no-lease tls-untrusted slots audit results ;;
        1800) set -- tls-full tls-soak ssh steady expire blind noadmit invalid-cap cooled minimum sustained soc-high cell-high adc-hot adc-lost normal slots audit results ;;
        *) echo 'check=duration value=unsupported limit=552,1800'; exit 1 ;;
    esac
fi
for case in "$@"; do
    case "$case" in
        slots) for n in 0 1 2 3 4; do run slots-$n slots "$n"; done ;;
        tls-*)
            if ! test -f "$TMPDIR/openssl"; then
                debugfs -R "dump /usr/bin/openssl $TMPDIR/openssl" "${DISK:?}" >"$out/extract.log" 2>&1
            fi
            run "$case" vm "${case#tls-}" ;;
        receipt) run receipt receipt ;;
        static) run static audit static ;;
        audit) run audit audit ;;
        results) run results results ;;
        *) run test-"$case" guest "$case" ;;
    esac
done
exit "$failed"
