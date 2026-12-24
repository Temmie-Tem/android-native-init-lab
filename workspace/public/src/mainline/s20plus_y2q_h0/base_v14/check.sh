#!/bin/bash
# Repo root. Same private H and F mirror inputs as base_v13. Each boot
# and loader batch takes vm5.lock. No network or phone path.
set -eu
umask 077
here=$(dirname "$0")
out=$1
shift
export TMPDIR=$(realpath "$out/tmp") PYTHONDONTWRITEBYTECODE=1
run() {
    local label=$1
    shift
    if python3 -Bu "$here/fixture.py" "$out" "$@" >"$out/$label.log" 2>&1; then
        echo "$label complete"
    else
        echo "check=$label value=$? limit=0"
        rc=1
    fi
}
rc=0
if [ "$#" = 0 ]; then
    case "$(cat "$out/duration")" in
        552) set -- tls-full ssh normal hot missing p-readback readback-clock p-changed crash freeze radio wifi-fail tls-offline tls-no-lease tls-untrusted slots audit results ;;
        1800) set -- tls-full tls-soak ssh steady expire blind noadmit invalid-cap cooled minimum sustained soc-high cell-high adc-hot adc-lost normal slots audit results ;;
        *) exit 2 ;;
    esac
fi
for mode in "$@"; do
    case "$mode" in
        slots) for i in 0 1 2 3 4; do run "slots-$i" slots "$i"; done ;;
        slots-[0-4]) run "$mode" slots "${mode#slots-}" ;;
        tls-*) run "$mode" vm "${mode#tls-}" ;;
        static) run static audit static ;;
        audit|results) run "$mode" "$mode" ;;
        *) run "test-$mode" guest "$mode" ;;
    esac
done
exit "$rc"
