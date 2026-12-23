#!/bin/bash
source "$(dirname "$0")/../env.sh"
mode=$1
case "$mode" in
    board|model) out=$A; ref=$Y;;
    warm-*) out=$D/warm; ref=$U; mode=${mode#warm-};;
    *) exit 2;;
esac
obj=$out/obj-$mode
mkdir -p "$obj"
cp "$ref/obj-$mode/.config" "$obj/.config"
export KBUILD_BUILD_HOST=y2q KBUILD_BUILD_TIMESTAMP='2026-12-23 00:00:00 UTC'
kmake() {
    job make -j5 -C "$out/src" O="$obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$@"
}
kmake olddefconfig
"$L/scripts/diffconfig" "$ref/obj-$mode/.config" "$obj/.config" >"$out/$mode.diffconfig"
grep -E '(DISPCC_8250|8250|ARM_QCOM_CPUFREQ_HW|SCSI_UFS|USB_DUMMY_HCD|IOMMU)' "$out/$mode.diffconfig" || :
kmake Image
file "$obj/arch/arm64/boot/Image" "$obj/init/base.o"
