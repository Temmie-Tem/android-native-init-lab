#!/bin/bash
# Sample short jobs during the burst and abuse phases. Use once monitor.sh is live.
set -eu
h=$(dirname "$0")
w=$1
guest() { flock "$w/control.lock" python3 "$h/vm.py" "$w" run; }
case "$2" in
start)
    { echo "cat > /run/jobs.py <<'PY'"; cat "$h/jobs.py"; echo PY
      echo 'python3 -B /run/jobs.py </dev/null >/run/jobs.out 2>&1 &'
    } | guest ;;
stop)
    echo 'touch /run/stop-jobs; sleep 1; test ! -s /run/jobs.out && cat /run/jobs.jsonl' |
        guest | sed '/^$/d' > "$w/jobs.jsonl" ;;
*) exit 2 ;;
esac
