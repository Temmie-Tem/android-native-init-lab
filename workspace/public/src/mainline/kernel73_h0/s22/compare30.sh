#!/bin/bash
# Offline only. Start with s22 products from rebuild.sh in a fresh output area.
source "$(dirname "$0")/../env.sh"
unset KERNEL73_VM_ROOT
export KERNEL73_COMPARE30=1
src=$D/s22
export D=$R/workspace/private/scratch/server473
mkdir "$D"
mkdir "$D/s22"
cp -a "$src"/{kernel-build,Image,board.dtb,kbuild,vm-modules} "$D/s22/"
python3 "$C/s22/watch.py" "$(cat "$D/s22/kernel-build/include/config/kernel.release")" \
    "$D"/s22/{kbuild,vm-modules}/g0q_wdt_lifecycle.ko
cd "$R"
for phase in prepare short long board; do
    nice -n 15 python3 -Bu "$C/s22/root.py" "$phase"
done
file "$D/s22/capped/"*/init
nice -n 15 python3 -Bu "$C/s22/loader.py" build
taskset -c 0,1,3,6,8,10 bash "$C/s22/entry.sh"
nice -n 15 python3 -Bu "$C/s22/loader.py" pack
for duration in short long; do
    bash "$C/s22/vm.sh" "$duration" "trial-73-$duration"
done
nice -n 15 python3 -Bu "$C/s22/seal.py"
