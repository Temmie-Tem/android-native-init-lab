# Source from this directory's scripts only. Keep all products private.
set -euo pipefail
umask 077
C=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
P=$(dirname "$(dirname "$C")")
R=$(realpath "$P/../../..")
M=$(realpath "$R/../android-native-init-lab")
D=$R/workspace/private/scratch/move73
K=$R/workspace/private/scratch/kernel-move
L=$K/src/linux-7.3.11
B=$P/mainline/s20plus_y2q_h0
V=$P/platform/base_v2
S=$V/resident_ram
H=$M-honey/workspace/private
F=$H/scratch/server5
Y=$M-s20usb/workspace/private/analysis/s20plus-y2q-base-v1.2-20261223
U=$M-usbhost/workspace/private/analysis/s20-u7cw
export C R M P K D L B V S H F Y U TMPDIR="$D/tmp"
mkdir -p "$TMPDIR"
cd "$D"
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1 KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=h0 KBUILD_BUILD_VERSION=1 SOURCE_DATE_EPOCH=0 KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 +0000"
deps=$M/workspace/private/outputs
inc=$deps/s22plus-mainline-canary-h0-20261027-1/build-deps/root/usr/include
export HOSTCFLAGS="-O2 -I$inc -I$inc/x86_64-linux-gnu" HOSTLDFLAGS="-L$deps/s22plus-wdt-h0-20261208/system-libs"
job() { python3 "$C/job.py" "$@"; }
export A=$R/workspace/private/analysis/move73-y2q
if [[ ${KERNEL73_COMPARE30:-0} == 1 ]]; then
    export A=$R/workspace/private/analysis/compare73-y2q
fi
