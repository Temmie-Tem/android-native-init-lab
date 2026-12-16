#!/bin/bash
# From lab root, with a fresh private output directory as $1.
set -euo pipefail
w=$(realpath "$1")
g=workspace/private/tools/generic-arm64-guest/root
v=6.12.94+deb13-arm64
[[ $w == "$PWD"/workspace/private/outputs/s22plus-honeydispatch-vm-* ]]
source_root=workspace/private/outputs/s22plus-m4-sysv-qal_p234/working.ext4
[[ -d $w && ! -e $w/root.ext4 && ! -L $w/root.ext4 ]]
cp --reflink=auto --sparse=always "$source_root" "$w/root.ext4"
stat -c '%i %h %s %b' "$source_root" "$w/root.ext4"
mkdir "$w/initrd" "$w/initrd/dev" "$w/initrd/root"
aarch64-linux-gnu-gcc -Wall -Wextra -Werror -static -Os -s "$(dirname "$0")/init.c" -o "$w/initrd/init"
file "$w/initrd/init"
if [[ ! -d $w/lib/modules ]]; then
    mkdir "$w/lib"
    cp -r "$g/usr/lib/modules" "$w/lib/"
    depmod -b "$w" "$v"
fi
for m in virtio_mmio virtio_blk virtio_net virtio_rng ext4 nf_tables nft_ct; do
    modprobe -d "$w" --set-version "$v" --show-depends "$m"
done | awk '$1=="insmod" && !seen[$2]++ {print $2}' | while read -r x; do
    name=$(basename "$x" .xz)
    xz -dc "$x" > "$w/initrd/$name"
    echo "/$name"
done > "$w/initrd/modules"
(cd "$w/initrd" && find . -print0 | cpio --null -o -H newc --owner 0:0 | gzip -1 > ../boot.gz)
