#!/bin/bash
# Build from the read-only port sources. No external module in the Image.
set -euo pipefail
umask 077
R=$(git rev-parse --show-toplevel)
M=$(realpath "$R/../android-native-init-lab")
P=$R/workspace/public/src
C=$P/mainline/kernel73_h0
W=$R/workspace/private
D=$W/scratch/ufs73
K=$W/scratch/kernel-move
L=$K/src/linux-7.3.11
B=unused
export M P C D K L B TMPDIR=$D PYTHONDONTWRITEBYTECODE=1
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0
export KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000" LC_ALL=C
deps=$M/workspace/private/outputs
inc=$deps/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu" HOSTLDFLAGS="-L$deps/s22plus-wdt-h0-20261208/system-libs"
mkdir -p "$D"
cd "$D"
kmake() { nice -n 12 make -s -j4 -C src O="$D/obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$@"; }
exec 9</tmp/claude-1000/s/771088834033/scratchpad/jobs/kbuild.lock
flock 9
if ! test -d obj; then
    cfg=$W/scratch/move73/s22/kernel-build/.config
    echo "e6afee02514fb15e0d1baea3fb9d07103e5a86f779a0471dc971b12564dd3c7e  $cfg" | sha256sum -c -
    python3 -B "$C/stage.py" s22 .
    mkdir obj
    cp "$cfg" obj/.config
    src/scripts/config --file obj/.config -e CFS_BANDWIDTH -e NFT_CONNLIMIT
    kmake olddefconfig
    src/scripts/diffconfig "$cfg" obj/.config
fi
grep -Fx CONFIG_CFS_BANDWIDTH=y obj/.config
grep -Fx CONFIG_NFT_CONNLIMIT=y obj/.config
kmake Image
file obj/arch/arm64/boot/Image
sha256sum obj/.config obj/arch/arm64/boot/Image
drv=drivers/net/wireless/broadcom/brcm80211
kmake net/rfkill/rfkill.ko net/wireless/cfg80211.ko "$drv/brcmutil/brcmutil.ko" \
    drivers/phy/qualcomm/phy-qcom-qmp-pcie.ko "$drv/brcmfmac/brcmfmac.ko" \
    "$drv/brcmfmac/wcc/brcmfmac-wcc.ko" drivers/iio/adc/qcom-spmi-adc5.ko \
    drivers/iio/adc/qcom-vadc-common.ko net/netfilter/nft_limit.ko \
    net/netfilter/{nf_nat,nft_chain_nat,nft_nat,nft_masq}.ko \
    net/llc/llc.ko net/802/stp.ko net/bridge/bridge.ko drivers/net/veth.ko
cp src/drivers/watchdog/gunyah_wdt.c src/lab/watch/
for mod in watch panel wlan power; do kmake M="$D/src/lab/$mod" modules; done
if ! test -d legacy; then python3 -B "$C/s22/storage73/modules.py"; fi
for mod in board pci cold sd pci-s1 pci-s2 pci-faults watchdog; do
    kmake M="$D/$mod" modules
    file "$mod"/*.ko
done
python3 -B "$C/s22/storage73/export.py"
