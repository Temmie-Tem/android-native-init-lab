#!/bin/bash
# Run from the worktree root. SSH is the read-only base build directory.
set -eu
umask 077
here=$(realpath "$(dirname "$0")")
d=$PWD/workspace/private/analysis/s20plus-y2q-diagnostics-20261223
mkdir -p "$d/tmp"
export TMPDIR=$d/tmp PYTHONPYCACHEPREFIX=$d/pycache
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=y2q KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC"
case $1 in
board) path=candidate/linux-6.18; build=candidate/kernel-build
pin=4daace3b5cd6864d93b9e46290bd34d5e29911664a8341df805701f1a8d80dab ;;
model) path=model-src; build=usb-model-kernel
pin=176e1e4e9de42f895270e5602fb3bf077f1b4ae3fcd522fc284fbb9c99ac9170 ;;
*) exit 2 ;;
esac
k=$d/$path
obj=$d/$build
ref=${SSH:?}/../s20plus-y2q-usb-mux-return4-20261223
if [ ! -d "$obj" ]; then
    mkdir -p "$obj"
    cp -a "$ref/$path" "$k"
    cp "$SSH/$build/.config" "$obj/"
    cp "$SSH/candidate/y2q-trial-data.h" "$k/init/"
fi
check() { echo "$pin  $obj/.config" | sha256sum -c -; }
check
if [ "${2:-}" != prepare ]; then
    python3 -B "$here/registers.py" "$ref/candidate/linux-6.18" "$SSH/candidate/board.dtb" "$d"
    cp "$d/registers.h" "$here/readers.c" "$k/init/"
    if [ "$1" = model ]; then
        sed -i '1i#define Y2Q_MODEL 1' "$k/init/readers.c"
    fi
    grep -q '^obj-y += readers.o$' "$k/init/Makefile" || echo 'obj-y += readers.o' >> "$k/init/Makefile"
fi
for goal in olddefconfig Image; do
    make -s -C "$k" O="$obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j6 "$goal"
    check
done
file "$obj/arch/arm64/boot/Image" "$obj/vmlinux"
