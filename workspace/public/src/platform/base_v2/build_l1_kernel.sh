#!/bin/bash
# Host only. Build from the already patched SK02 sources, never in the donor.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../../.." && pwd)
outputs=$root/../android-native-init-lab/workspace/private/outputs
base=$(realpath "$outputs/s22plus-performance-h0-20261214")
out=$root/workspace/private/outputs/s22plus-base-v2-h0-20261218/integrated-kernel
b=$out/kernel
[[ $(realpath -m "$out") == "$out" ]]
mkdir -p "$out"
mkdir "$b" "$b/.tmp"
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG LOCALVERSION MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
deps="$outputs/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include"
export HOSTCFLAGS="-O2 -I$deps -I$deps/x86_64-linux-gnu" HOSTLDFLAGS="-L$outputs/s22plus-wdt-h0-20261208/system-libs" TMPDIR="$b/.tmp"
(cd "$base/kernel" && sha256sum -c ../SHA256SUMS)
sha256sum /usr/bin/aarch64-linux-gnu-gcc "$base"/{build-kernel.sh,cc.inc,pd.inc,guarded-unused.patch,kernel/.config,kernel/arch/arm64/boot/Image} "$here/l1.config" > "$out/inputs.sha256"
grep -q '^c10c95e33f7952108205a06da8f877fb60d772ff4a7ce15cfba6966320b71911 ' "$out/inputs.sha256"
grep -q '^50d0961827e521a7c06d7794d4b15282559a117d365a149aaca5726917ab1603 ' "$out/inputs.sha256"
cd "$b"
"$base/src/scripts/kconfig/merge_config.sh" -m "$base/kernel/.config" "$here/l1.config"
k=(make -s -C "$base/src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j16)
"${k[@]}" olddefconfig
while read -r line; do grep -Fxq "$line" .config; done < "$here/l1.config"
"$base/src/scripts/diffconfig" "$base/kernel/.config" .config | tee "$out/config.diff"
"${k[@]}" Image modules_prepare
"${k[@]}" drivers/watchdog/gunyah_wdt.ko
cmp "$base/kernel/include/config/kernel.release" include/config/kernel.release
file arch/arm64/boot/Image drivers/watchdog/gunyah_wdt.ko
sha256sum .config arch/arm64/boot/Image vmlinux.symvers Module.symvers drivers/watchdog/gunyah_wdt.ko > "$out/kernel.sha256"
