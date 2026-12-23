#!/bin/bash
source "$(dirname "$0")/../env.sh"
case "$1" in
    board|model) out=$A; mode=$1;;
    warm-board|warm-model) out=$D/warm; mode=${1#warm-};;
    *) exit 2;;
esac
cd "$out"
obj=obj-$mode
mkdir -p "keep-$mode/arch/arm64/boot"
mv "$obj"/{.config,System.map,vmlinux} "keep-$mode/"
mv "$obj"/arch/arm64/boot/Image "keep-$mode/arch/arm64/boot/"
rm -rf "$obj" src
mv "keep-$mode" "$obj"
