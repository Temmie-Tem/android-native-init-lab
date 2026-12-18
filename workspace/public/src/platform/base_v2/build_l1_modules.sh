#!/bin/bash
# Reproduce L0's packaged modules in a separate O= tree, including the
# out-of-tree station link mode and the actual hardware watchdog driver.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../../.." && pwd)
private=$(realpath "$root/../android-native-init-lab/workspace/private")
outputs=$private/outputs
out=$root/workspace/private/outputs/s22plus-base-v2-l1-h0-20261218
src=$outputs/s22plus-performance-h0-20261214/src
b=$out/module-build
[[ $(realpath "$out") == "$out" ]]
mkdir "$b"
cp -a --reflink=auto "$out/kernel/." "$b/"
unset LD_LIBRARY_PATH LD_PRELOAD KCFLAGS KCPPFLAGS KAFLAGS KBUILD_OUTPUT KCONFIG_CONFIG LOCALVERSION MAKEFLAGS ARCH CROSS_COMPILE CC HOSTCC
export PATH=/usr/bin:/bin LC_ALL=C KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
deps="$outputs/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include"
export HOSTCFLAGS="-O2 -I$deps -I$deps/x86_64-linux-gnu" HOSTLDFLAGS="-L$outputs/s22plus-wdt-h0-20261208/system-libs" TMPDIR="$b/.tmp"
k=(make -s -C "$src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j12)
brcm=drivers/net/wireless/broadcom/brcm80211
"${k[@]}" net/rfkill/rfkill.ko net/wireless/cfg80211.ko "$brcm/brcmutil/brcmutil.ko" \
    drivers/phy/qualcomm/phy-qcom-qmp-pcie.ko
wifi=$private/analysis/s22plus-wifi-20261129
port=$src/$brcm/brcmfmac
"${k[@]}" "M=$port" "MO=$b/station-port" \
    "KCFLAGS=-fmacro-prefix-map=$src/=$wifi/donor-source/ -fmacro-prefix-map=$port/=" \
    brcmfmac.ko wcc/brcmfmac-wcc.ko
mkdir "$b"/{adc,panel,wlan,power,watch}
cp "$src"/drivers/iio/adc/qcom-{vadc-common,spmi-adc5}.c "$b/adc/"
patch -s --fuzz=0 -d "$b/adc" -p4 < "$here/../../mainline/s22plus_root_handoff_h0/resident/fyg8-adc7-completion.patch"
echo 'obj-m := qcom-vadc-common.o qcom-spmi-adc5.o' > "$b/adc/Makefile"
cp "$outputs"/s22plus-oled-off-h0-20261207/r4/module/{Makefile,g0q_dsi0_panel_off.c,*.h} "$b/panel/"
cp "$here"/../../mainline/s22plus_wifi_h0/post_arm_gate/{Kbuild,g0q_wlan_gate.c} "$b/wlan/"
cp "$outputs"/s22plus-v2-soak12h-board-20261217/inputs/long/meter/{Makefile,pc_service_power.c,*.h} "$b/power/"
cp "$outputs"/s22plus-wdt-h0-20261208/w12-usb-first/hw-module/gunyah_wdt.c "$b/watch/"
cp "$outputs"/s22plus-wdt-lifecycle-h0-20261213/mod/g0q_wdt_lifecycle.c "$b/watch/"
echo 'obj-m := gunyah_wdt.o g0q_wdt_lifecycle.o' > "$b/watch/Makefile"
for folder in adc panel wlan power watch; do
    "${k[@]}" "M=$b/$folder" modules
done
cmp "$out/kernel/.config" "$b/.config"
cmp "$out/kernel/vmlinux.symvers" "$b/vmlinux.symvers"
cd "$b"
find adc panel wlan power watch -type f \( -name '*.h' -o -name '*.c' -o -name Kbuild -o -name Makefile \) ! -name '*.mod.c' -print0 | sort -z | xargs -0 sha256sum > "$out/module-inputs.sha256"
find . -name '*.ko' ! -path './drivers/watchdog/*' -print0 | sort -z | xargs -0 sha256sum > "$out/modules.sha256"
file $(awk '{print $2}' "$out/modules.sha256")
