#!/bin/bash
source "$(dirname "$0")/../env.sh"
cases=$(python3 -B "$C/s20/warm_vm.py" cases)
for t in real normal absent no-acm $cases; do
    echo "$t"
    job python3 -Bu "$C/s20/warm_vm.py" "$t" >"$D/warm/test-$t.log" 2>&1
done
