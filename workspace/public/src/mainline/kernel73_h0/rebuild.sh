#!/bin/bash
# Host rebuild only. Run once per target in a fresh private output area.
source "$(dirname "$0")/env.sh"
target=${1:-}
if [[ ${KERNEL73_COMPARE30:-0} == 1 && $target != s20 ]]; then
    echo "check=compare_target value=$target limit=s20 (use s22/compare30.sh for g0q)" >&2
    exit 2
fi
exec 8>"$D/compile.lock"
flock -n 8
job python3 "$C/verify.py"
case "$target" in
s22)
    mkdir s22
    echo "f1395e2f520cbfaad1600e096e3c56fb5cada36bb8d74e354cafebde4f6868c8  $F/kernel-build/.config" | sha256sum -c -
    echo "5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb  $F/dtb" | sha256sum -c -
    job python3 "$C/stage.py" s22 s22
    job python3 "$C/s22/disk.py"
    mkdir s22/obj
    cp "$F/kernel-build/.config" s22/obj/.config
    cp "$F/dtb" s22/board.dtb
    for goal in olddefconfig Image; do
        job make -j6 -C s22/src O="$D/s22/obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "$goal"
    done
    file s22/obj/arch/arm64/boot/Image
    bash "$C/s22/modules.sh"
    job python3 "$C/s22/collect.py"
    for case in prepare floor short home long board; do job python3 "$C/s22/root.py" "$case"; done
    job python3 "$C/s22/preroute.py"
    job python3 "$C/s22/loader.py" build
    bash "$C/s22/ncm.sh"
    bash "$C/s22/icc.sh"
    bash "$C/s22/clean.sh"
    (cd "$R" && bash "$C/s22/entry.sh")
    job python3 "$C/s22/loader.py" pack
    job python3 "$C/s22/replay.py"
    job python3 "$C/s22/storage_vm.py"
    ;;
s20)
    echo "b8614add70afd9e030686aeeb914e9fb38c4e5c56654c32b6d4cfd95e7a92e4f  $Y/obj-board/.config" | sha256sum -c -
    echo "c7e7f6d6e4f109eb4fae6efa11f7f0bda91a774e9622f3f57f4f68038afb2abd  $Y/obj-model/.config" | sha256sum -c -
    bash "$C/s20/prepare.sh"
    bash "$C/s20/dt.sh"
    for mode in board model; do
        if [[ $mode == model ]]; then job python3 "$C/stage.py" s20 "$A" model; fi
        bash "$C/s20/kernel.sh" "$mode"
        bash "$C/s20/clean.sh" "$mode"
    done
    job python3 "$C/s20/package.py"
    if [[ ${KERNEL73_COMPARE30:-0} == 1 ]]; then
        bash "$C/s20/replay.sh"
    else
        job python3 "$B/base_v1/tests/replay.py" "$M/workspace/private/raw-logs" /tmp/claude-1000/s/771088834033/scratchpad/runs
    fi
    bash "$C/s20/vm.sh"
    if [[ ${KERNEL73_COMPARE30:-0} == 1 ]]; then job python3 "$C/s20/seal.py"; fi
    ;;
warm)
    job python3 "$C/s20/warm.py" scan
    for mode in board model; do
        job python3 "$C/s20/warm.py" "$mode"
        bash "$C/s20/kernel.sh" "warm-$mode"
        bash "$C/s20/clean.sh" "warm-$mode"
    done
    (
        exec 9</tmp/claude-1000/s/771088834033/scratchpad/vm3.lock
        flock -w 1200 9
        job python3 "$B/ufs12/reply_test.py"
        job python3 "$C/s20/replies.py"
    )
    job python3 "$C/s20/warm_vm.py" prepare
    bash "$C/s20/warm_vm.sh"
    ;;
*) echo 'Expected s22, s20 or warm' >&2; exit 2;;
esac
