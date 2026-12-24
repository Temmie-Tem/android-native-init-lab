#!/bin/bash
# Local retained lab inputs, no network or device backend.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
main=$(realpath "$root/../android-native-init-lab")
out=$root/workspace/private/analysis/s20-disk-id-h0
src=${KERNEL_TREE:-$main-superspeed/workspace/private/scratch/kernel-move/src/linux-7.3.11}
: "${KBUILD_LOCK:?set the shared kbuild.lock path}" "${VM_LOCK:?set the shared vm6.lock path}"
mkdir -p "$out"
export ID_BUILD
ID_BUILD=$(mktemp -d "$out/build.XXXXXXXX")
trap 'rm -rf -- "$ID_BUILD"' EXIT
export TMPDIR=$ID_BUILD PYTHONPYCACHEPREFIX=$ID_BUILD/pyc
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LC_ALL=C
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0
export KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
deps=$main/workspace/private/outputs
inc=$deps/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu" HOSTLDFLAGS="-L$deps/s22plus-wdt-h0-20261208/system-libs"
python3 -m py_compile "$here/replay.py"
aarch64-linux-gnu-gcc -std=gnu11 -O2 -static -Wall -Wextra -Werror "$here/identify.c" -o "$ID_BUILD/identify"
file "$ID_BUILD/identify"
obj=$ID_BUILD/obj
mkdir "$obj"
cp "$root/workspace/private/analysis/s20-f2fs-h0/vm/clocked/test.config" "$obj/.config"
"$src/scripts/config" --file "$obj/.config" -e SCSI -e BLK_DEV_SD -e SCSI_VIRTIO -e NET \
    -e CRYPTO -e CRYPTO_SHA256 -e CRYPTO_USER_API_HASH -d F2FS_FS -d EXT4_FS -d MD \
    -d BLK_DEV_LOOP -d MODULES -d KALLSYMS -d WIFI -d NETDEVICES -d WIRELESS -d INET \
    -d DEBUG_KERNEL -d SCSI_PROC_FS
(
    flock 9
    nice -n 10 make -C "$src" O="$obj" -j4 olddefconfig >"$out/config.log" 2>&1
    nice -n 10 make -C "$src" O="$obj" -j4 Image >"$out/build.log" 2>&1
) 9>>"$KBUILD_LOCK"
cp "$obj/.config" "$obj/System.map" "$out/"
(cd "$ID_BUILD" && sha256sum identify obj/.config obj/System.map obj/arch/arm64/boot/Image) >"$out/hashes.log"
nice -n 10 python3 -B "$here/replay.py" | tee "$out/results.log"
