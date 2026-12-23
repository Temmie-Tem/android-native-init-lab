#!/bin/bash
# Reproduce L0's packaged modules in a separate O= tree, including the
# out-of-tree station link mode and the actual hardware watchdog driver.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../../../.." && pwd)
private=$(realpath "$root/../android-native-init-lab/workspace/private")
outputs=$private/outputs
out=$root/workspace/private/outputs/s22plus-base-v2-h0-20261218/integrated-kernel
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
# Rebuild the exact wifi-ab port with this kernel's own symbol versions.
port=$wifi/followup/station-pool-reserve/port
station=$b/station-port
mkdir "$station"
(cd "$port" && find brcmfmac include -type f \( -name '*.c' -o -name '*.h' -o -name Makefile \) ! -name '*.mod.c' -exec cp --parents -t "$station" {} +)
git -C "$root" show 883af957f9abe88fb55bd6e979dfb54f1a015b26:workspace/public/src/mainline/s22plus_wifi_completion_h0/completion-recheck.patch > "$out/recheck.patch"
echo "35d47ad02f3f47b71db1a5d62730ce0ec1e089dcd3217f4e68160d5760c36b19  $out/recheck.patch" | sha256sum -c -
patch -s --fuzz=0 -d "$station" -p1 < "$out/recheck.patch"
"${k[@]}" "M=$station/brcmfmac" brcmfmac.ko wcc/brcmfmac-wcc.ko
mkdir "$b"/{adc,panel,wlan,power,watch}
cp "$src"/drivers/iio/adc/qcom-{vadc-common,spmi-adc5}.c "$b/adc/"
patch -s --fuzz=0 -d "$b/adc" -p4 < "$here/../../mainline/s22plus_root_handoff_h0/resident/fyg8-adc7-completion.patch"
echo 'obj-m := qcom-vadc-common.o qcom-spmi-adc5.o' > "$b/adc/Makefile"
cp "$outputs"/s22plus-oled-off-h0-20261207/r4/module/{Makefile,g0q_dsi0_panel_off.c,*.h} "$b/panel/"
cp "$here"/../../mainline/s22plus_wifi_h0/post_arm_gate/{Kbuild,g0q_wlan_gate.c} "$b/wlan/"
cp "$out"/../recheck-board01/board/meter/{Makefile,pc_service_power.c,pc_power_overlay.h,telemetry_core.h} "$b/power/"
cp "$outputs"/s22plus-wdt-h0-20261208/w12-usb-first/hw-module/gunyah_wdt.c "$b/watch/"
cp "$outputs"/s22plus-wdt-lifecycle-h0-20261213/mod/g0q_wdt_lifecycle.c "$b/watch/"
echo 'obj-m := gunyah_wdt.o g0q_wdt_lifecycle.o' > "$b/watch/Makefile"
for folder in adc panel wlan power watch; do
    "${k[@]}" "M=$b/$folder" modules
done
cmp "$out/kernel/.config" "$b/.config"
cmp "$out/kernel/vmlinux.symvers" "$b/vmlinux.symvers"
cd "$b"
find station-port adc panel wlan power watch -type f \( -name '*.h' -o -name '*.c' -o -name Kbuild -o -name Makefile \) ! -name '*.mod.c' -print0 | sort -z | xargs -0 sha256sum > "$out/module-inputs.sha256"
find . -name '*.ko' ! -path './drivers/watchdog/*' -print0 | sort -z | xargs -0 sha256sum > "$out/modules.sha256"
file $(awk '{print $2}' "$out/modules.sha256")
