#!/bin/bash
# Build only in the private shadow. Same source edits and stock heat ceilings.
set -euo pipefail
umask 077
here=$PWD/workspace/public/src/platform/base_v2/resident_ram
w=$PWD/workspace/private/scratch/server4
k=$PWD/workspace/private/server7-image/leased-kernel
deps=$PWD/../android-native-init-lab/workspace/private
vendor=$deps/work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel
cfg=$PWD/workspace/private/diskroot/kernel-build/.config
export TMPDIR=$PWD/workspace/private/server7-image/tmp
mkdir -p "$TMPDIR" "$k"
lock=$(cd "$here/../diskroot" && python3 -B -c 'import seal_short,os;seal_short.vm_lock();print(os.environ["VM7_LOCK"])')
exec 9>"${lock%/*}/jobs/kbuild.lock"
flock 9
if ! test -e "$w"; then
    mkdir -p "$w/overlay"
    cp "$PWD/workspace/private/diskroot/dtb" "$w/overlay/merged.dtb"
fi
# Use the historical preparation and the same compiler environment. Check
# every rendered source against the measured shared heat build.
python3 -B - "$here/server4_kernel.sh" "$k/build" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text()
s=s.replace('scratch/ram30/kernel-build/.config','diskroot/kernel-build/.config')
s=s.replace('8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934','f1395e2f520cbfaad1600e096e3c56fb5cada36bb8d74e354cafebde4f6868c8')
s=s.replace('(cd "$b" && "$src/scripts/kconfig/merge_config.sh" -m "$cfg" "$perf/bwmon.config")','cp "$cfg" "$b/.config"')
s=s[:s.index('"${k[@]}" olddefconfig')]
Path(sys.argv[2]).write_text(s)
PY
source "$k/build" final "$vendor"
sha256sum -c --quiet <<PINS
7c99265f8a1290200b810db1ed66cebd7fbb12321e7fc08d6f4a6b417b648334  $src/drivers/interconnect/core.c
ab1fd3933bbbbe18c2c35890524c498574f8e636f4deeb6fa3dc56af33add7d8  $src/drivers/soc/qcom/icc-bwmon.c
PINS
export TMPDIR=$b/.tmp
cp "$cfg" "$b/.config"
"$src/scripts/config" --file "$b/.config" -e CFS_BANDWIDTH -e NFT_CONNLIMIT
"${k[@]}" olddefconfig
diff -u "$cfg" "$b/.config" || test $? = 1
"${k[@]}" Image
file "$b/arch/arm64/boot/Image"
cp "$b/arch/arm64/boot/Image" "$b/System.map" "$b/.config" "$b/vmlinux.symvers" "$PWD/workspace/private/server7-image/leased-kernel"
sha256sum "$b/.config" "$b/arch/arm64/boot/Image"
