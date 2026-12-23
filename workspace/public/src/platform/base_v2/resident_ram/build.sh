#!/bin/bash
# Run from the worktree root. Reuse the ACM sources read-only via Kbuild O=.
set -euo pipefail
umask 077
out=$PWD/workspace/private/scratch/ram30/kernel-build
in=$PWD/../android-native-init-lab-acm/workspace/private/outputs/acm
deps=$PWD/../android-native-init-lab/workspace/private/outputs
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG LOCALVERSION MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
inc=$deps/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu" HOSTLDFLAGS="-L$deps/s22plus-wdt-h0-20261208/system-libs" TMPDIR=$out/.tmp
mkdir -p "$out/.tmp"
echo "97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148  $in/kernel/.config" | sha256sum -c -
sed 's/^CONFIG_BLK_DEV_SD=y$/# CONFIG_BLK_DEV_SD is not set/' "$in/kernel/.config" > "$out/.config"
k=(make -s -C "$in/src" "O=$out" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j5)
"${k[@]}" olddefconfig
for opt in BLK_DEV_SD SCSI_UFSHCD VIRTIO_BLK MMC USB_STORAGE BLK_DEV_NVME; do
    grep -Fx "# CONFIG_$opt is not set" "$out/.config"
done
diff -U0 "$in/kernel/.config" "$out/.config" || test "$?" = 1
"${k[@]}" Image
cmp "$out/include/config/kernel.release" "$in/kernel/include/config/kernel.release"
file "$out/arch/arm64/boot/Image"
cp "$out/arch/arm64/boot/Image" "$out/../Image"
sha256sum "$out/.config" "$out/arch/arm64/boot/Image"
