#!/bin/bash
# H0. Only the private copies of core.c and f_ncm.c are writable inputs.
set -euo pipefail
umask 077
here=$PWD/workspace/public/src/platform/base_v2/resident_ram
w=$PWD/workspace/private/scratch/server3
in=$PWD/../android-native-init-lab-acm/workspace/private/outputs/acm/src
m=$PWD/../android-native-init-lab
deps=$m/workspace/private/outputs
cfg=$PWD/workspace/private/scratch/ram30/kernel-build/.config
timer=$m/workspace/public/src/platform/base_v2/perf/ncm-flush.patch
src=$w/src
b=$w/kernel-build
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG LOCALVERSION MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1
export SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
inc=$deps/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu" HOSTLDFLAGS="-L$deps/s22plus-wdt-h0-20261208/system-libs"
export TMPDIR=$b/.tmp PYTHONDONTWRITEBYTECODE=1
mkdir -p "$TMPDIR"
sha256sum -c --quiet <<EOF
8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934  $cfg
2682c56e7a9e1ed079c188a876628b429903af5f795aab2ee6fc9b4f88c84bc7  $timer
ded1d371853a25c2fc7e485f251f2ad3829b3e062a8cc8d7b319f8c5e747f746  $in/drivers/interconnect/core.c
bb9de74ed95cae3d7799222e5bafd8551c9910aae6f24fde517997fd46c6d497  $in/drivers/usb/gadget/function/f_ncm.c
71a1e5f324a3a7a148b8bd21fb85d006976c9b207135c04f80094c97071fbb37  $in/drivers/interconnect/qcom/sm8450.c
8d3d9e53e64a63783eab8d8c2a78d9c9fe3131fef6ee29662bcebd129c65b21c  $in/drivers/interconnect/qcom/icc-rpmh.c
7107045e1fd81591bf9abf42f8bb2660e4bb10ff48db938f06852fd59baa06f5  $in/drivers/interconnect/qcom/bcm-voter.c
EOF
if [[ ! -d $src ]]; then
    python3 -B - "$in" "$src" <<'PY'
from pathlib import Path
import shutil, sys
def shadow(src, out, edits):
    out.mkdir()
    for item in src.iterdir():
        dst = out / item.name
        paths = [e[1:] for e in edits if e[0] == item.name]
        if not paths:
            dst.symlink_to(item)
        elif item.is_dir():
            shadow(item, dst, paths)
        else:
            shutil.copyfile(item, dst)
shadow(*map(Path, sys.argv[1:]), [Path(f).parts for f in
       ('drivers/interconnect/core.c', 'drivers/usb/gadget/function/f_ncm.c')])
PY
    patch -s -d "$src" -p1 --batch --fuzz=0 < "$timer"
    cp "$cfg" "$b/.config"
fi
echo "0c12460759232f2988d964b225d0ab5c9eb61c12558787db136afa6f2d41a8bd  $src/drivers/usb/gadget/function/f_ncm.c" | sha256sum -c --quiet
case ${1:-final} in
    ncm) cmp "$in/drivers/interconnect/core.c" "$src/drivers/interconnect/core.c" ;;
    final)
        python3 -B "$here/server3_stock.py" "$deps/s22plus-abl-dt-d0-20261027-1/live.fdt" "${2:?retained FYG8 msm-kernel required}" "$w/dtb" "$w/stock.h"
        cat "$in/drivers/interconnect/core.c" "$w/stock.h" "$here/server3_icc.inc" > "$src/drivers/interconnect/core.c"
        ;;
    *) exit 2;;
esac
k=(make -s -C "$src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j6)
"${k[@]}" olddefconfig
cmp "$cfg" "$b/.config"
"${k[@]}" Image
cmp "$cfg" "$b/.config"
cmp "$b/include/config/kernel.release" "$PWD/workspace/private/scratch/ram30/kernel-build/include/config/kernel.release"
file "$b/arch/arm64/boot/Image" "$b"/drivers/{interconnect/core,usb/gadget/function/f_ncm}.o
sha256sum "$b"/{.config,arch/arm64/boot/Image,vmlinux.symvers} "$src"/drivers/{interconnect/core.c,usb/gadget/function/f_ncm.c}
