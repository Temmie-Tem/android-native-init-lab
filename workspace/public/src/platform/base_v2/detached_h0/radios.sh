#!/bin/bash
# H0 only. Build external modules in a new private directory, never in the donor.
set -euo pipefail
umask 077
w=$1
src=$2/src
out=$2/kernel
mkdir -p "$w"/{virtual,lib/arm64,crypto}
cp -r "$src/net/"{mac80211,wireless,rfkill} "$w/"
cp "$src/drivers/net/wireless/virtual"/mac80211_hwsim* "$w/virtual/"
# The virtual 7.2.11 fast TX path warned and stalled encrypted traffic.
# Use ordinary mac80211 TX on the simulated radios only. Keep WPA2.
sed -i '/ieee80211_hw_set(hw, SUPPORT_FAST_XMIT);/d' "$w/virtual/mac80211_hwsim_main.c"
cp "$src/lib/crypto"/{gf128hash,arc4}.c "$w/lib/"
cp "$src/lib/crypto/arm64"/{ghash-neon-core.S,polyval-ce-core.S,gf128hash.h} "$w/lib/arm64/"
cp "$src/crypto"/{ctr,ccm,gcm}.c "$w/crypto/"
echo 'obj-m := lib/ crypto/ rfkill/ wireless/ mac80211/ virtual/' > "$w/Makefile"
cat >"$w/lib/Makefile" <<'K'
obj-m := libarc4.o libgf128hash.o
libarc4-y := arc4.o
libgf128hash-y := gf128hash.o arm64/ghash-neon-core.o arm64/polyval-ce-core.o
CFLAGS_gf128hash.o += -I$(src)/arm64
K
echo 'obj-m := ctr.o ccm.o gcm.o' > "$w/crypto/Makefile"
cat >"$w/virtual/Makefile" <<'K'
obj-m := mac80211_hwsim.o
mac80211_hwsim-y := mac80211_hwsim_main.o mac80211_hwsim_nan.o
K
unset MAKEFLAGS KBUILD_OUTPUT KCONFIG_CONFIG KCFLAGS CROSS_COMPILE
export TMPDIR=$w
make -j3 -s -C "$out" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- M="$w" modules
file "$w"/*/*.ko
