#!/bin/bash
set -euo pipefail
d=$(realpath "$1")
mode=$2
case "$mode" in
    board) src=$d/candidate/linux-6.18; obj=$d/candidate/kernel-build ;;
    model) src=$d/model-src; obj=$d/usb-model-kernel ;;
    *) exit 2 ;;
esac
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=y2q KBUILD_BUILD_VERSION=1 KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC"
export TMPDIR="$d/tmp"
if [[ $3 == olddefconfig ]]; then
    "$src/scripts/config" --file "$obj/.config" -e ARM64_ERRATUM_1508412 -e THERMAL -d THERMAL_OF -d THERMAL_NETLINK \
        -e CPU_FREQ -e CPU_FREQ_DEFAULT_GOV_CONSERVATIVE -d CPU_FREQ_DEFAULT_GOV_SCHEDUTIL \
        -d ARM_QCOM_CPUFREQ_HW -d CPU_THERMAL -d WATCHDOG -d QCOM_TSENS -d NVMEM_QCOM_QFPROM
fi
make -s -j6 -C "$src" "O=$obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$3"
sha256sum "$obj/.config"
