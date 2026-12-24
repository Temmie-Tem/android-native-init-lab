#!/bin/bash
# Run in a fresh fixture workspace after fixtures.py and kernel.sh. No real media.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
w=$(git rev-parse --show-toplevel)/workspace/private
d=$w/scratch/ufs73
export TMPDIR=$d PYTHONDONTWRITEBYTECODE=1
v=$1
case "$v" in 72|73) ;; *) exit 2;; esac
case "$2" in
    core)
        python3 -Bu commands.py "$v" >"$d/commands$v.log"
        python3 -Bu compare.py "$v" init cut recover wrong damaged missing nokeys badkeys \
            noselector full rescue altered spent station resume >"$d/core$v.log"
        ;;
    heat)
        python3 -Bu compare.py "$v" heat-idle heat-apt >"$d/heat$v.log" ;;
    lease)
        python3 -Bu compare.py "$v" withdraw-before withdraw-apt withdraw-idle silent >"$d/lease$v.log" ;;
    publication)
        python3 -Bu compare.py "$v" points old >"$d/matrix$v.log" ;;
    *) exit 2;;
esac
