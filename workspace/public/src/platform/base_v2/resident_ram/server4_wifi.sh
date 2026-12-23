#!/bin/bash
# H0. Reproduce the resident's module before applying the functional subset of
# f2bda90ccd (pktid0.patch, P) and its two inherited PCIe DMA index barriers.
set -euo pipefail
umask 077
here=$PWD/workspace/public/src/platform/base_v2/resident_ram
w=$PWD/workspace/private/scratch/server4
d=$PWD/../android-native-init-lab/workspace/private/analysis/s22plus-wifi-completion-20261217
m=$w/module
b=$w/kernel-build
export TMPDIR=$b/.tmp
original=$(realpath ../android-native-init-lab/workspace/private/outputs/s22plus-performance-h0-20261214/src)
sha256sum -c --quiet <<EOF
a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a  $d/build-fixed/brcmfmac/brcmfmac.ko
78c4b8a8baab7be037dad4eb9c13a22b9172eedb291d6ddbdf675a7af03e91d7  $d/build-fixed/brcmfmac/msgbuf.c
d33422cc400483d82bd4afdc39b5928b24fe2873ab48d63e3ce87d06022de0ce  $d/build-fixed/brcmfmac/pcie.c
c9385d27f6ef2a4683d56ac41c141b6344aead11182ced7173bb6a904f5d5b40  $d/extra.symvers
13268266c3ea8d1780d7a45256c9864ed83091a2108445cee89378144e3d9e62  $b/arch/arm64/boot/Image
EOF
mkdir "$m"
(cd "$d/build-fixed"
 find brcmfmac include -type f \( -name '*.h' -o -name '*.c' -o -name Makefile \) \
     ! -name '*.mod.c' -exec cp --parents '{}' "$m" \;)
# Use the final server4 Kbuild tree. The additional symbols come only from
# the retained cfg80211, brcmutil and rfkill modules.
k=(make -s -C "$w/src" "O=$b" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j6)
"${k[@]}" modules_prepare
cp "$b/vmlinux.symvers" "$b/Module.symvers"
build_module() {
    # Reproduce the retained __FILE__ literals in inline kernel headers.
    "${k[@]}" M="$m/brcmfmac" KBUILD_EXTRA_SYMBOLS="$d/extra.symvers" \
        KCFLAGS="-fmacro-prefix-map=$w/src/include=$original/include" modules
}
build_module
cmp "$d/build-fixed/brcmfmac/brcmfmac.ko" "$m/brcmfmac/brcmfmac.ko"
patch -s --batch --fuzz=0 -p1 -d "$m" < "$here/server4_wifi.patch"
build_module
file "$m"/brcmfmac/{msgbuf.o,pcie.o,brcmfmac.ko}
sha256sum "$m"/brcmfmac/{msgbuf.c,pcie.c,brcmfmac.ko}
