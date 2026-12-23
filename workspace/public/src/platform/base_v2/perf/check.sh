#!/bin/bash
# Offline only. Run at the lab worktree root. Never build in a donor.
set -euo pipefail
umask 077
here=$PWD/workspace/public/src/platform/base_v2/perf
outputs=$PWD/../android-native-init-lab/workspace/private/outputs
ram=$PWD/../android-native-init-lab-resident/workspace/private/scratch
source_dir=$PWD/../android-native-init-lab-acm/workspace/private/outputs/acm/src
stock=$outputs/s22plus-abl-dt-d0-20261027-1/live.fdt
base=$ram/ram30-armed/dtb
config=$ram/ram30/kernel-build/.config
[[ -f $here/check.sh && -f $source_dir/Makefile && -f $base && -f $stock ]]
[[ $(sha256sum "$config" | cut -d' ' -f1) == 8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934 ]]
out=$(mktemp -d "$PWD/workspace/private/scratch/server-perf.XXXXXXXX")
echo "Private build: $out"
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C TMPDIR=$out PYTHONPYCACHEPREFIX=$out/pycache
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1
export SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
inc=$outputs/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu"
export HOSTLDFLAGS="-L$outputs/s22plus-wdt-h0-20261208/system-libs"
python3 -m py_compile "$here/build_dt.py" "$here/test.py"
python3 -B "$here/build_dt.py" "$source_dir" "$base" "$stock" "$out"

# Use private copies along the two patched paths. All other sources are
# read-only inputs via symlinks, with all generated files in Kbuild O=.
src=$out/src
b=$out/kernel
mkdir "$src" "$b"
python3 -B - "$source_dir" "$src" <<'PY'
from pathlib import Path
import sys
import shutil
donor, dst = map(Path, sys.argv[1:])
def shadow(src, out, paths):
    for item in src.iterdir():
        child = out / item.name
        tails = [path[1:] for path in paths if path[0] == item.name]
        if not tails:
            child.symlink_to(item)
        elif item.is_dir():
            child.mkdir()
            shadow(item, child, tails)
        else:
            shutil.copyfile(item, child)
shadow(donor, dst, [Path(path).parts for path in (
    'drivers/usb/gadget/function/f_ncm.c',
    'Documentation/devicetree/bindings/interconnect/qcom,msm8998-bwmon.yaml')])
PY
for change in bwmon-binding ncm-flush; do
    patch -s -d "$src" -p1 --batch --forward --fuzz=0 < "$here/$change.patch"
done
(cd "$b" && "$src/scripts/kconfig/merge_config.sh" -m "$config" "$here/bwmon.config") > "$out/merge.log"
k=(make -s -C "$src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j4)
"${k[@]}" olddefconfig
sed 's/^CONFIG_QCOM_ICC_BWMON=m$/CONFIG_QCOM_ICC_BWMON=y/' "$config" | cmp - "$b/.config"
grep -qx 'CONFIG_QCOM_ICC_BWMON=y' "$b/.config"
objs=(drivers/soc/qcom/icc-bwmon.o drivers/usb/gadget/function/{f_ncm,u_ether}.o drivers/usb/dwc3/gadget.o)
"${k[@]}" "${objs[@]}" > "$out/kbuild.log" 2>&1
for object in "${objs[@]}"; do
    file "$b/$object" | grep 'ARM aarch64'
done
flags=(-std=gnu11 -O2 -Wall -Wextra -Werror)
gcc "${flags[@]}" "$here/bench.c" -o "$out/bench-host"
aarch64-linux-gnu-gcc "${flags[@]}" -static -s "$here/bench.c" -o "$out/bench"
file "$out/bench" | grep 'ARM aarch64.*statically linked'
python3 -B "$here/test.py" "$out" "$base" "$stock"
du -sh "$out"
