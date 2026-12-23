#!/bin/bash
source "$(dirname "$0")/../env.sh"
q=$H/scratch/ram30/qemu
testdir=$(mktemp -d "$TMPDIR/icc.XXXXXXXX")
trap 'rm -rf "$testdir"' EXIT
cd "$testdir"
mkdir dev sys
nice -n 15 aarch64-linux-gnu-gcc -Wall -Werror -Os -static -s "$C/s22/icc.c" -o init
file init
printf 'dev\nsys\ninit\n' | cpio -o -H newc --quiet --owner=0:0 >init.cpio
exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm3.lock
flock -w 1200 9
LD_LIBRARY_PATH="$q/lib/x86_64-linux-gnu" nice -n 15 timeout -k 3 60 "$q/bin/qemu-system-aarch64" \
    -machine virt,gic-version=3 -cpu cortex-a76 -smp 2 -m 768 -nodefaults -nic none \
    -no-reboot -display none -serial stdio -monitor none -kernel "$D/s22/Image" -initrd init.cpio \
    >"$D/s22/icc.log" 2>&1
python3 - "$D/s22/icc.log" <<'PY'
from pathlib import Path
import sys
log = Path(sys.argv[1]).read_text()
for key,n in [('S4_MODEL PASS',1),('ready=1 irq=1',2),('S4_MEM ',4),('fault_mask=0 fallback=0',1),
              ('cooling=0 qos_errors=0 cap_kHz=0,0,0',1),('model=1 dram=unavailable',1)]:
    if log.count(key)!=n:
        raise ValueError(f'check={key!r} value={log.count(key)} limit={n}')
print('PASS S4 kernel model')
PY
