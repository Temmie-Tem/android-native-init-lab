#!/bin/bash
# Keep the original namespace, timeout, CPU set and assertions. Map only this build.
source "$(dirname "$0")/../env.sh"
cd "$R"
sed -e 's/^slot=vm$/slot=vm3/' \
    -e 's|old=\$p/scratch/ram30|old=$H/scratch/ram30|' \
    -e 's|mkdir "\$w/\$2"|mkdir "$D/s22/$2"|' \
    -e 's|--ro-bind "\$w/\$f"|--ro-bind "$D/s22/$f"|' \
    -e 's|--ro-bind "\$w/capped|--ro-bind "$D/s22/capped|' \
    -e 's|--bind "\$w/\$2"|--bind "$D/s22/$2"|' \
    -e 's|c=\$w/carrier|c=$D/s22/carrier|' \
    "$S/server5_vm.sh" >"$D/s22/vm-$1.sh"
exec bash "$D/s22/vm-$1.sh" "$@"
