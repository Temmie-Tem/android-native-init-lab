#!/bin/bash
# H0 only. Reuse private VM inputs, with neither pass-through devices nor VM disks.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
source "$here/../kernel73_h0/env.sh"
cd "$R"
w=$R/workspace/private
scratch=/tmp/claude-1000/s/771088834033/scratchpad
test -x "$w/outputs/idle73/sample"
out=$(mktemp -d "$w/analysis/meter-XXXXXXXX")
echo "VM output $out"
export TMPDIR=$out
cleanup() {
    # All are private copies created under this invocation's mktemp directory.
    rm -rf "$out"/{kernel,obj-model,candidate,keys,input} "$out"/s22/{Image,lean,model,vm-client,capped}
    rm -f "$out"/vm-ssh/{virt.dtb,peer,vm.rd}
}
trap cleanup EXIT
case "${1:-}" in
y2q)
    mkdir -p "$out"/{candidate/ramfs,obj-model/arch/arm64/boot}
    ln -s "$Y/input" "$out/input"
    cp "$Y/candidate"/{initrd.gz,link.h,peers.h,build-id.h} "$out/candidate/"
    cp "$Y/obj-model/arch/arm64/boot/Image" "$out/obj-model/arch/arm64/boot/"
    cp -a "$Y/keys" "$out/keys"
    exec 9<"$scratch/vm3.lock"
    flock -w 900 9
    nice -n 10 timeout -k 4 160 python3 -Bu "$here/vm_check.py" y2q "$out"
    ;;
g0q)
    # For December's retained pre-fix server5 fixture, rebuild just the VM
    # registration module using the exact retained exports. Never change the donor.
    build=$out/kernel
    mkdir -p "$build/obj" "$out/s22/capped"
    cp -a "$D/s22"/{Image,lean,model,vm-client} "$out/s22/"
    cp -a "$D/s22/capped/vm-short" "$out/s22/capped/"
    (
        exec 8>"$scratch/jobs/kbuild.lock"
        flock -w 900 8
        python3 "$C/stage.py" s22 "$build"
        cp "$D/s22/kernel-build/.config" "$build/obj/"
        kmake() {
            nice -n 15 make -j6 -C "$build/src" O="$build/obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$@"
        }
        kmake olddefconfig modules_prepare
        cmp "$D/s22/kernel-build/.config" "$build/obj/.config"
        cmp "$D/s22/kernel-build/include/config/kernel.release" "$build/obj/include/config/kernel.release"
        cp "$D/s22/kernel-build/vmlinux.symvers" "$build/obj/Module.symvers"
        model=$build/src/lab/model
        mkdir -p "$model"
        src=$M-earlywdt/workspace/private/outputs/s22plus-armed-finish-h0-20261223/vm2
        cp "$src"/{g0q_wdt_lifecycle.c,model_smc.h,Makefile} "$model/"
        patch -d "$model" --forward --batch --fuzz=0 -p1 < "$C/s22/model-version.patch"
        cp "$build/src/drivers/watchdog/gunyah_wdt.c" "$model/"
        kmake M="$model" modules
        file "$model/g0q_wdt_lifecycle.ko"
        nice -n 15 python3 "$here/vm_check.py" prepare "$out"
    )
    rm -rf "$build/obj" "$build/src"
    sed -e 's/^slot=vm$/slot=vm3/' -e 's|old=\$p/scratch/ram30|old=$H/scratch/ram30|' \
        -e 's|mkdir "\$w/\$2"|mkdir "$out/s22/$2"|' \
        -e 's|--ro-bind "\$w/\$f"|--ro-bind "$out/s22/$f"|' \
        -e 's|--ro-bind "\$w/capped|--ro-bind "$out/s22/capped|' \
        -e 's|--bind "\$w/\$2"|--ro-bind "$p/outputs/idle73" "$p/outputs/idle73" --bind "$out/s22/$2"|' \
        -e 's|platform/base_v2/resident_ram/server5_vm.py|mainline/server_measure/vm_check.py|' \
        -e 's/^exec taskset -c [0-9,]* timeout/exec timeout/' \
        "$S/server5_vm.sh" > "$out/functional.sh"
    export out
    bash "$out/functional.sh" short trial-meter
    ;;
*) echo "check=VM value=${1:-missing} limit=y2q|g0q" >&2; exit 2;;
esac
