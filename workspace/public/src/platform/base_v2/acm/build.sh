#!/bin/bash
# Offline, in a new private output tree. No changes in the retained L1 tree.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../../../.." && pwd)
outputs=$root/../android-native-init-lab/workspace/private/outputs
donor=$root/../android-native-init-lab-basev2/workspace/private/outputs/s22plus-base-v2-h0-20261218/integrated-kernel/kernel
out=$root/workspace/private/outputs/acm
b=$out/kernel
[[ $(realpath -m "$out") == "$out" ]]
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG LOCALVERSION MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
deps="$outputs/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include"
export HOSTCFLAGS="-O2 -I$deps -I$deps/x86_64-linux-gnu" HOSTLDFLAGS="-L$outputs/s22plus-wdt-h0-20261208/system-libs" TMPDIR="$b/.tmp"
mkdir -p "$out"
mkdir "$b" "$b/.tmp"
cd "$b"
echo "f7e65db3501aa6150bd649c6a12db462198b08640ab76b359491c3dd91ccc7b8  $donor/.config" | sha256sum -c -
src=$out/src
"$src/scripts/kconfig/merge_config.sh" -m "$donor/.config" "$here/console.config"
k=(make -s -C "$src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j4)
"${k[@]}" olddefconfig
while read -r line; do grep -Fxq "$line" .config; done < "$here/console.config"
"$src/scripts/diffconfig" "$donor/.config" .config | tee "$out/config.diff"
"${k[@]}" Image modules_prepare
"${k[@]}" drivers/usb/class/cdc-acm.ko CONFIG_USB_DUMMY_HCD=m drivers/usb/gadget/udc/dummy_hcd.ko
cmp "$donor/include/config/kernel.release" include/config/kernel.release
file arch/arm64/boot/Image drivers/usb/{class/cdc-acm,gadget/udc/dummy_hcd}.ko
sha256sum .config arch/arm64/boot/Image drivers/usb/{class/cdc-acm,gadget/udc/dummy_hcd}.ko > "$out/kernel.sha256"
