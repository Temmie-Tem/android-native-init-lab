#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Run from repo root against a private copy of the retained performance H0 tree.
set -euo pipefail
umask 077
y=workspace/public/src/mainline/s20plus_y2q_h0
x=$y/wifi/rc0
d=$PWD/workspace/private/scratch/y2q-wifi-h0
b=$d/linux
h=$d/rc0
z=$h/build
[[ $(realpath "$b") == "$b" && $(realpath "$h") == "$h" ]]
mkdir -p "$z"
export TMPDIR=$d LC_ALL=C
if ! timeout 10 patch -s -d "$b" --dry-run --force -R -F0 -p1 < "$x/rc0.patch" >/dev/null; then
    timeout 10 patch -s -d "$b" --batch --forward -F0 -p1 < "$x/rc0.patch"
fi
cp "$x/y2q-id.inc" "$b/drivers/pci/controller/dwc/"
awk 'NR==FNR {sub(/^# /,""); split($0,a,/[ =]/); skip[a[1]]=1; next}
     {s=$0; sub(/^# /,"",s); split(s,a,/[ =]/); if (!(a[1] in skip)) print}' \
    "$x/rc0.config" "$h/base.config" > "$z/.config"
cat "$x/rc0.config" >> "$z/.config"
k=(make -s -C "$b" "O=$z" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j3)
timeout -k 10 120 "${k[@]}" olddefconfig
for item in PM_OPP PCIE_QCOM PHY_QCOM_QMP_PCIE ARM_SMMU USB_CONFIGFS_ACM; do
    grep -qx "CONFIG_$item=y" "$z/.config"
done
if grep -Eq '^CONFIG_(NET|BRCMFMAC|FW_LOADER|MODULES|BLOCK|CMDLINE_FORCE)=[ym]' "$z/.config"; then exit 1; fi
timeout -k 10 2400 "${k[@]}" Image
timeout 15 aarch64-linux-gnu-gcc -E -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
    -I "$y" -I "$b/scripts/dtc/include-prefixes" -I "$b/arch/arm64/boot/dts/qcom" \
    "$x/rc0-id.dts" -o "$h/board.pp"
timeout 15 "$z/scripts/dtc/dtc" -I dts -O dtb -o "$h/board.dtb" "$h/board.pp" 2>"$h/dtc.log"
# Retain the original gadget, UDC wait, bounded transmit window and PID 1 park.
sed -e '/^static _Noreturn void send_witness/i #include "acm.inc"' \
    -e '/static const char marker/c\    char marker[640];\n    int size = snprintf(marker, sizeof(marker), "\\n" WITNESS " %s", result);\n    if (size < 1 || (size_t)size >= sizeof(marker)) park("SIZE", EINVAL);' \
    -e 's/sizeof(marker) - 1/size/g' \
    -e '/^    mount_runtime();/a\    read_rc0();\n    dprintf(STDERR_FILENO, "%s", result);' \
    "$y/init.c" > "$h/init.c"
grep -q 'write(fd, marker, size)' "$h/init.c"
printf '#define Y2Q_BUILD_ID "%s"\n' "$(head -c16 /dev/urandom | od -An -tx1 | tr -d ' \n')" > "$h/build-id.h"
timeout 45 aarch64-linux-gnu-gcc -Os -Wall -Wextra -Werror -static -s -I "$x" -o "$h/init" "$h/init.c"
file "$h/init" "$z/arch/arm64/boot/Image"
printf 'dir /config 0755 0 0\ndir /dev 0755 0 0\nnod /dev/console 0600 0 0 c 5 1\nfile /init %s/init 0755 0 0\ndir /sys 0755 0 0\n' "$h" > "$h/initramfs.list"
timeout 15 "$z/usr/gen_init_cpio" -t 0 "$h/initramfs.list" | gzip -9n > "$h/initrd.gz"
