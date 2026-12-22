#!/bin/bash
# H0 derivative of platform/base_v2/acm/build.sh. Only build Image and DTB.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../../.." && pwd)
outputs=$root/../android-native-init-lab/workspace/private/outputs
board=$outputs/s22plus-bv2-early-fsa-board/sealed
out=$root/workspace/private/outputs/s22plus-usbeth-h0
src=$out/src
b=$out/kernel
[[ $(realpath -m "$out") == "$out" ]]
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG LOCALVERSION MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
deps="$outputs/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include"
export HOSTCFLAGS="-O2 -I$deps -I$deps/x86_64-linux-gnu" HOSTLDFLAGS="-L$outputs/s22plus-wdt-h0-20261208/system-libs" TMPDIR="$b/.tmp"
mkdir -p "$out"
mkdir "$b" "$b/.tmp"
cd "$out"
cp "$board"/{kernel,dtb} "$b/.tmp/"
(cd "$b/.tmp" && sha256sum -c - <<'SUM'
ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591  kernel
2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19  dtb
SUM
)
cp -a --reflink=auto "$outputs/s22plus-performance-h0-20261214/src" "$src"
patch -d "$src/drivers/usb/dwc3" -p1 --fuzz=0 < "$here/peripheral-only.patch"
# Keep even the extract-ikconfig scratch files local.
sed 's|=/tmp/|=$TMPDIR/|' "$src/scripts/extract-ikconfig" > extract.sh
sh extract.sh "$b/.tmp/kernel" > board.config
cp "$b/.tmp/dtb" usb2.dtb
node=/soc@0/usb@a600000
fdtput -t s usb2.dtb "$node" dr_mode otg
fdtput -t s usb2.dtb "$node" role-switch-default-mode peripheral
cd "$b"
"$src/scripts/kconfig/merge_config.sh" -m ../board.config "$here/usb.config"
k=(make -s -C "$src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j4)
"${k[@]}" olddefconfig
while read -r line; do grep -Fxq "$line" .config; done < "$here/usb.config"
"$src/scripts/diffconfig" ../board.config .config | tee ../config.diff
"${k[@]}" Image
sh ../extract.sh arch/arm64/boot/Image | cmp .config -
file arch/arm64/boot/Image ../usb2.dtb
sha256sum .config arch/arm64/boot/Image ../usb2.dtb
