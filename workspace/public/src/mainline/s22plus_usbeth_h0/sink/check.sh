#!/bin/bash
# Standalone H0 build and one VM. No full kernel build. Arguments in order:
# fresh private directory, clean 7.3.11 tree, retained S22 move73 directory
# (Image, board.dtb, kernel-build), FYG8 AP extraction, FYG8 vendor source,
# historical private outputs directory, lab QEMU root.
set -euo pipefail
umask 077
[[ $# == 7 ]]
here=$(dirname "$(realpath "$0")")
d=$(realpath -m "$1")
private=$(realpath "$here/../../../../../private")
[[ $d == "$private"/analysis/* && ! -e $d ]]
k=$(realpath "$2")
t=$(realpath "$3")
mkdir "$d"
export TMPDIR="$d" PYTHONDONTWRITEBYTECODE=1
pin() {
    local got
    got=$(sha256sum "$1" | cut -c1-64)
    if [[ $got != "$2" ]]; then
        echo "check=${1##*/} measured=$got limit=$2" >&2
        exit 1
    fi
}
pin "$t/Image" 796148ea726573859ebfb1d587c11112b2da325efcc17a825de1a28614c5a670
pin "$t/kernel-build/.config" e6afee02514fb15e0d1baea3fb9d07103e5a86f779a0471dc971b12564dd3c7e
pin "$t/kernel-build/vmlinux.symvers" a4b5fc805b74d99371c8939d81bdcb5d655b6a6d66292657ca6878bb49a10742
pin "$t/kernel-build/System.map" c0e6fe6940ba4df75dffec19723c3c47526ee40502715e76c303765af726b013
python3 -B "$here/prepare.py" "$d/kbuild" "$k" "$t/board.dtb" "$4" "$5" "$6" >"$d/render.log"
mkdir "$d/obj"
cp "$t/kernel-build/.config" "$d/obj/"
make_opts=(-s -C "$k" -j4 O="$d/obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
nice -n 14 make "${make_opts[@]}" olddefconfig modules_prepare >"$d/headers.log" 2>&1
cmp "$t/kernel-build/.config" "$d/obj/.config"
cp "$t/kernel-build/vmlinux.symvers" "$d/obj/Module.symvers"
nice -n 14 make "${make_opts[@]}" M="$d/kbuild" i2c-qcom-geni.o modules >"$d/compile.log" 2>&1
bash "$here/vm.sh" "$d" "$t/Image" "$7" >"$d/check.log"
cp "$t/kernel-build/"{.config,System.map} "$d/"
(cd "$d" && sha256sum .config System.map kbuild/*.{c,h,inc,o,ko} rd/init initrd.gz guest.log >build.sha256)
(cd "$here" && sha256sum *.c *.h *.patch *.py *.sh >"$d/source.sha256")
# Only disposable trees in this exclusively created private output.
rm -rf -- "$d/rd" "$d/initrd.gz" "$d/obj" "$d/kbuild"
cat "$d/render.log" "$d/check.log"
