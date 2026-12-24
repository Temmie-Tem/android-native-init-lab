#!/bin/bash
# Offline only. H points to the retained honey private directory. F holds
# the signed package pool index. No tool is run in another checkout.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
src=workspace/public/src/mainline/s20plus_y2q_h0/ct4
p=workspace/private/analysis/s20plus-y2q-ct4-20261224
export TMPDIR="$PWD/$p/tmp" PYTHONDONTWRITEBYTECODE=1
export H="${H:?server5 package cache parent}" F="${F:?diskroot5 package pool parent}"
python3 -B "$src/tests/phone.py" "${CT1_LOGS:?retained raw log parent}" "$p" >"$p/replay.log" 2>&1
python3 -B "$src/tests/recorded.py" "$p" "$CT1_LOGS" >"$p/recorded.log" 2>&1
python3 -B "$src/tests/client.py" "$p" >"$p/client.log" 2>&1
python3 -B "$src/tests/time_and_logs.py" >"$p/unit.log" 2>&1
python3 -B "$src/../ct3/tests/continue.py" >"$p/continue.log" 2>&1
for variant in offline no-lease untrusted full; do
    nice -n 5 python3 -Bu "$src/tests/vm.py" "$p" "$variant" >"$p/tls-$variant.log" 2>&1
done
for test in ssh hot missing p-changed p-readback normal freeze crash radio wifi-fail; do
    nice -n 5 python3 -Bu "$src/../ct1/tests/guest.py" "$p" "$test" >"$p/test-$test.log" 2>&1
done
nice -n 5 python3 -Bu "$src/../ct3/tests/clock.py" "$p" p-readback >"$p/clock.log" 2>&1
python3 -B "$src/tests/results.py" "$p" >"$p/results.log" 2>&1
for part in 0 1 2 3 4; do
    nice -n 5 python3 -Bu "$src/../base_v1/tests/slots.py" "$p" "$part" >"$p/slots-$part.log" 2>&1
done
python3 -B "$src/tests/audit.py" "$p" >"$p/audit.log" 2>&1
python3 -B "$src/../ct3/tests/receipt.py" "$p"
