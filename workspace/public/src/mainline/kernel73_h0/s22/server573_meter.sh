#!/bin/bash
# Reproduce the 30 min object first. Build only the read-only meter for 6 h.
set -euo pipefail
umask 077
c=$(cd "$(dirname "$0")/.." && pwd)
root=$(git rev-parse --show-toplevel)
inputs=$root/workspace/public/src/scripts/lab/build_inputs.py
python3 -B "$inputs" prepare server5-73
base=$(python3 -B "$inputs" resolve s22-73)
source=$(python3 -B "$inputs" resolve s22-73-source)
w=$root/workspace/private/scratch/server5-73
old=$(python3 -B "$inputs" resolve s22-server5)/scratch/server5/kbuild
export TMPDIR=$w TMP=$w TEMP=$w PYTHONDONTWRITEBYTECODE=1
export C=$c K=$source L=$w/upstream/linux-7.3.11 B=unused
export KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0
export KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000" LC_ALL=C
deps=$(python3 -B "$inputs" resolve s22-headers)
inc=$deps/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu-"
export HOSTLDFLAGS="-L$deps/lib"
mkdir -p "$w"
cd "$w"
mkdir upstream
tar -xf "$source/linux-7.3.11.tar.xz" -C upstream
mkdir prep
python3 "$c/stage.py" s22 prep
cd prep
mkdir obj
cp "$base/kernel-build/.config" obj/
km() {
    make -s -j6 -C src O="$PWD/obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$@"
}
km modules_prepare
cmp "$base/kernel-build/.config" obj/.config
cmp "$base/kernel-build/include/config/kernel.release" obj/include/config/kernel.release
cp "$base/kernel-build/vmlinux.symvers" obj/Module.symvers
mod=$PWD/src/lab/power
km M="$mod" modules
cmp "$mod/pc_service_power.ko" "$base/kbuild/pc_service_power.ko"
echo "30 min reproduction PASS"
for f in telemetry_core.h pc_power_overlay.h; do cmp "$old/$f" "$mod/$f"; done
sed '/^#if defined(PC_POWER_DAY)/,/^#elif defined(PC_POWER_HOUR)/ {
    s/SAMPLE_COUNT 61$/SAMPLE_COUNT 721/
    s/LAST_SAMPLE_MS 1950000$/LAST_SAMPLE_MS 21750000/
}' "$mod/pc_service_power.c" >six.c
sed '/^module_init(setup);$/a MODULE_IMPORT_NS("IIO_CONSUMER");' "$old/pc_service_power.c" | cmp - six.c
cp six.c "$mod/pc_service_power.c"
km M="$mod" modules
mkdir "$w/kbuild"
cp "$mod"/{pc_service_power.c,pc_service_power.ko,telemetry_core.h,pc_power_overlay.h} "$w/kbuild/"
file "$w/kbuild/pc_service_power.ko"
modinfo -F vermagic "$w/kbuild/pc_service_power.ko"
sha256sum "$w/kbuild/pc_service_power.ko"

# Only for dummy-virt. The original staged fixture had 7.3 vermagic and a
# stale 7.2 release literal, whereas the corrected model was cleaned up.
v=$(python3 -B "$inputs" resolve s22-watch)
model=$PWD/src/lab/model
mkdir "$model"
cp "$v"/{Makefile,g0q_wdt_lifecycle.c,model_smc.h} "$model/"
patch -d "$model" --forward --batch --fuzz=0 -p1 < "$c/s22/model-version.patch"
cp src/drivers/watchdog/gunyah_wdt.c "$model/"
km M="$model" modules
file "$model"/*.ko
cmp "$model/gunyah_wdt.ko" "$base/vm-modules/gunyah_wdt.ko"
python3 "$c/s22/watch.py" "$(cat obj/include/config/kernel.release)" "$model/g0q_wdt_lifecycle.ko"
# Reproduce the phone pair for comparison. Only the original run 30
# objects extracted from its AP will go into the new delivery.
cp src/drivers/watchdog/gunyah_wdt.c src/lab/watch/
km M="$PWD/src/lab/watch" modules
file src/lab/watch/*.ko
