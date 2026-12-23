#!/bin/bash
source "$(dirname "$0")/../env.sh"
for name in upstream compare; do
    input=$C/s20/compare.dts
    if [[ $name == upstream ]]; then input=$B/base_v1/y2q.dts; fi
    nice -n 15 aarch64-linux-gnu-gcc -E -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
        -I"$B/base_v1" -I"$L/scripts/dtc/include-prefixes" -I"$L/arch/arm64/boot/dts/qcom" \
        "$input" -o "$A/$name.pp"
    dtc -I dts -O dtb -o "$A/$name.dtb" "$A/$name.pp" 2>"$A/$name.dtc"
done
sha256sum "$A"/*.dtb
cmp "$A/compare.dtb" "$Y/candidate/board.dtb"
cmp <(dtc -q -s -I dtb -O dts "$A/compare.dtb") <(dtc -q -s -I dtb -O dts "$A/input/reference.dtb")
cp "$A/compare.dtb" "$A/candidate/board.dtb"
