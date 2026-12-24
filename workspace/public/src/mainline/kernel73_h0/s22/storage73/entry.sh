#!/bin/bash
# Use the same EL1/EL2/EL3 split-RAM loader fixture, under the storage VM lock.
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
d="$PWD/workspace/private/scratch/ufs73"
src="$PWD/workspace/public/src/platform/base_v2/restart_trials/vm.sh"
sed -e 's/restart1|stall1|restart2/ufs73-cold/' -e 's@/vm.lock@/vm7.lock@' "$src" > "$d/entry.sh"
grep -Fq 'maxmem=1280M' "$d/entry.sh"
grep -Fq '/vm7.lock' "$d/entry.sh"
exec bash "$d/entry.sh" ufs73-cold loader
