#!/bin/bash
set -eu
h=$(dirname "$0")
w=$1
guest() { flock "$w/control.lock" python3 "$h/vm.py" "$w" run; }
{ echo "cat > /run/sample.py <<'PY'"; cat "$h/sample.py"; echo PY; } | guest >/dev/null
while true; do
    echo 'python3 /run/sample.py' | guest | sed '/^$/d' >> "$w/samples.jsonl"
    if grep -q '^C end' "$w/phases"; then break; fi
    sleep 29
done
