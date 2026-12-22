#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Hardware-free subset of mainline/s22plus_wifi_completion_h0/vm.py and init.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
d=$PWD/workspace/private/scratch/y2q-wifi-h0
b=$d/out
brcm=drivers/net/wireless/broadcom/brcm80211
src=$d/linux/$brcm/brcmfmac
q=$d/qemu/usr
export TMPDIR=$d
work=$(mktemp -d "$d/check.XXXXXX")
cp "$here/test_y2q.c" "$work/"
sed -n '1,4p
        /^#define BRCMF_FW_MAX_NVRAM_SIZE/,/^void brcmf_fw_nvram_free/{ /^void brcmf_fw_nvram_free/!p; }
        /^static bool y2q_file_matches/,/^}/p
        /^struct brcmf_fw {/,/^};/p
        /^static int brcmf_fw_request_nvram_done/,/^}/p' "$src/firmware.c" > "$work/nvram.inc"
printf 'obj-m := test_y2q.o\nccflags-y += -I%s -I%s/../include\n' "$src" "$src" > "$work/Makefile"
timeout -k 5 120 make -s -C "$d/linux" "O=$b" "M=$work" ARCH=arm64 \
    CROSS_COMPILE=aarch64-linux-gnu- -j2 modules
file "$work/test_y2q.ko"
mkdir -p "$work/root"/{dev,sys,proc,bin}
cp "$d/busybox" "$work/root/bin/"
cp "$b"/{net/rfkill/rfkill.ko,net/wireless/cfg80211.ko} "$b/$brcm"/{brcmutil/brcmutil.ko,brcmfmac/brcmfmac.ko,brcmfmac/wcc/brcmfmac-wcc.ko} \
    "$work/test_y2q.ko" "$work/root/"
cat > "$work/root/init" <<'INIT'
#!/bin/busybox sh
b=/bin/busybox
$b mount -t devtmpfs devtmpfs /dev
exec </dev/ttyAMA0 >/dev/ttyAMA0 2>&1
$b mount -t sysfs sysfs /sys
$b mount -t proc proc /proc
fail() { echo "FAIL $1"; $b dmesg | $b tail -35; $b poweroff -f; exit 1; }
for m in rfkill cfg80211 brcmutil brcmfmac brcmfmac-wcc test_y2q; do
    $b insmod "/$m.ko" || fail "$m"
done
test -d /sys/bus/pci/drivers/brcmfmac || fail registration
test ! -e /sys/class/net/wlan0 || fail interface
$b dmesg | $b grep 'Y2Q PASS' || fail tests
if $b dmesg | $b grep -Eq 'BUG:|Oops:|WARNING: CPU:|Call trace:'; then fail kernel; fi
echo "Y2Q VM clean, no wlan0"
$b poweroff -f
INIT
chmod 700 "$work/root/init"
(cd "$work/root" && find . -mindepth 1 | LC_ALL=C sort | cpio --quiet -o -H newc | gzip -n -1 > ../ram.gz)
echo "Guest log $work/serial"
flock -w 3600 /tmp/claude-1000/s/771088834033/scratchpad/vm3.lock timeout -k 10 1800 \
    timeout -k 5 90 env LD_LIBRARY_PATH="$q/lib/x86_64-linux-gnu" \
    "$q/bin/qemu-system-aarch64" -nodefaults -machine virt,gic-version=3 \
    -cpu cortex-a76 -m 448M -smp 2 -display none -serial stdio -monitor none \
    -nic none -no-reboot -kernel "$d/Image" -initrd "$work/ram.gz" > "$work/serial" 2>&1
cat "$work/serial"
grep -q 'Y2Q PASS .*pci=registered stub=refused rc=-19' "$work/serial"
grep -q 'Y2Q VM clean, no wlan0' "$work/serial"
