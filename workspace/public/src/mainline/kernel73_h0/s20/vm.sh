#!/bin/bash
source "$(dirname "$0")/../env.sh"
testcase() { job python3 -Bu "$C/s20/vm.py" "$@"; }
testcase audit static >"$A/static.log" 2>&1
for t in normal ssh glitch throttle hot missing p-changed p-readback high-row bw-fail l3-fail radio live adc-old steady expire freeze crash init-hang bad-row stuck-freq p-entry-off sense adc-hot lost-write wifi-fail no-udc soc-high cell-high gauge adc-sid; do
    echo "$t"
    testcase guest "$t" >"$A/$t.log" 2>&1
    rm -f "$A/vm-$t/vm.rd"
done
for i in 0 1 2 3 4; do
    echo "slot group $i"
    testcase slots "$i" >"$A/slots-$i.log" 2>&1
done
testcase audit >"$A/audit.log" 2>&1
