#!/bin/bash
source "$(dirname "$0")/../env.sh"
kmake() {
    job make -j6 -C s22/src O="$D/s22/obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$@"
}
drv=drivers/net/wireless/broadcom/brcm80211
kmake net/rfkill/rfkill.ko net/wireless/cfg80211.ko "$drv/brcmutil/brcmutil.ko" \
    drivers/phy/qualcomm/phy-qcom-qmp-pcie.ko "$drv/brcmfmac/brcmfmac.ko" \
    "$drv/brcmfmac/wcc/brcmfmac-wcc.ko" drivers/iio/adc/qcom-spmi-adc5.ko \
    drivers/iio/adc/qcom-vadc-common.ko net/netfilter/nft_limit.ko drivers/watchdog/gunyah_wdt.ko
lab=$D/s22/src/lab
v=$M-earlywdt/workspace/private/outputs/s22plus-armed-finish-h0-20261223/vm2
mkdir -p "$lab/model"
cp "$v"/{g0q_wdt_lifecycle.c,model_smc.h,Makefile} "$lab/model/"
patch -d "$lab/model" --forward --batch --fuzz=0 -p1 < "$C/s22/model-version.patch"
for g in watch model; do cp s22/src/drivers/watchdog/gunyah_wdt.c "$lab/$g/"; done
for g in watch model panel wlan power; do kmake M="$lab/$g" modules; done
for g in driver pci sd; do kmake M="$D/s22/$g" modules; done
