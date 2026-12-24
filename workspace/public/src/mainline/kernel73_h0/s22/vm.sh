#!/bin/bash
# Keep the original namespace, timeout, CPU set and assertions. Map only this build.
source "$(dirname "$0")/../env.sh"
cd "$R"
suite=server5
if [[ ${KERNEL73_COMPARE30:-0} == 1 ]]; then
    D=$R/workspace/private/scratch/server473
    suite=server4
fi
D=${KERNEL73_VM_ROOT:-$D}
sed -e 's/^slot=vm$/slot=vm3/' \
    -e 's|old=\$p/scratch/ram30|old=$H/scratch/ram30|' \
    -e 's|mkdir "\$w/\$2"|mkdir "$D/s22/$2"|' \
    -e 's|--ro-bind "\$w/\$f"|--ro-bind "$D/s22/$f"|' \
    -e 's|--ro-bind "\$w/capped|--ro-bind "$D/s22/capped|' \
    -e 's|--bind "\$w/\$2"|--bind "$D/s22/$2"|' \
    -e 's|c=\$w/carrier|c=$D/s22/carrier|' \
    -e 's|--ro-bind "\$w/\$image"|--ro-bind "$D/s22/$image"|' \
    "$S/${suite}_vm.sh" >"$D/s22/vm-$1.sh"
exec bash "$D/s22/vm-$1.sh" "$@"
