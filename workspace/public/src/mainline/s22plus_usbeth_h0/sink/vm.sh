#!/bin/bash
# No device forwarding. Pass the prepared private directory, retained Image
# and QEMU tool root. Each run uses only an initramfs and the virt machine.
set -euo pipefail
umask 077
d=$(realpath "$1")
image=$(realpath "$2")
q=$(realpath "$3")
here=$(dirname "$(realpath "$0")")
export TMPDIR="$d"
mkdir -p "$d/rd/dev" "$d/rd/sys"
aarch64-linux-gnu-gcc -static -Os -s -Wall -Wextra -Werror "$here/init.c" -o "$d/rd/init"
cp "$d/kbuild/model.ko" "$d/rd/"
file "$d/rd/"{init,model.ko} "$d/kbuild/i2c-qcom-geni.o" >"$d/file.log"
(cd "$d/rd" && printf '%s\n' dev sys init model.ko | cpio --quiet -o -H newc | gzip -n >"$d/initrd.gz")
LD_LIBRARY_PATH="$q/usr/lib/x86_64-linux-gnu" timeout -k 2 45 nice -n 14 \
    "$q/usr/bin/qemu-system-aarch64" -nodefaults -machine virt,gic-version=3 \
    -cpu cortex-a76 -m 768M -smp 2 -no-reboot -display none -serial stdio \
    -monitor none -nic none -kernel "$image" -initrd "$d/initrd.gz" \
    </dev/null >"$d/guest.log" 2>&1
python3 -B "$here/verify.py" "$d/guest.log"
