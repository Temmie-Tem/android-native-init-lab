#!/bin/bash
source "$(dirname "$0")/../env.sh"
# Only disposable build products. Leave the image path available for the USB suite.
cmp s22/Image s22/obj/arch/arm64/boot/Image
rm -rf s22/obj s22/src s22/driver s22/pci s22/sd
mkdir -p s22/obj/arch/arm64/boot
ln "$D/s22/Image" s22/obj/arch/arm64/boot/Image
