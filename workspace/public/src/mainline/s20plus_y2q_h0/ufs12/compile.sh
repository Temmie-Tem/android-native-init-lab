#!/bin/bash
set -euo pipefail
here=$(realpath "$(dirname "$0")")
out=$(realpath "$1")
mode=$4
export TMPDIR=$out/tmp KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=y2q KBUILD_BUILD_VERSION=1 KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC"
python3 -B "$here/render.py" "$@"
make -s -j8 -C "$out/linux-$mode" O="$out/obj-$mode" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- Image
file "$out/obj-$mode/arch/arm64/boot/Image" "$out/obj-$mode/init/base.o"
sha256sum "$out/obj-$mode/arch/arm64/boot/Image"
