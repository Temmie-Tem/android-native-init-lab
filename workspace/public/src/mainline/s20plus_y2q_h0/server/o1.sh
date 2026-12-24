#!/bin/bash
# H0, from this checkout. No discovery, transport setup or device command.
set -euo pipefail
umask 077
root=$(git rev-parse --show-toplevel)
cd "$root"
server=$root/workspace/public/src/mainline/s20plus_y2q_h0/server
base=$server/../base_v1
meter=$server/../../server_measure
private=$root/workspace/private
locks=/tmp/claude-1000/s/771088834033/scratchpad
case ${1-} in
    a|b) dir=$private/analysis/s20-o1$1 ;;
    *) echo "check=variant value=${1-missing} limit=a,b" >&2; exit 2 ;;
esac
export TMPDIR=$dir/tmp PYTHONDONTWRITEBYTECODE=1

build() {
    mkdir "$dir"
    ln -s "$(realpath -e "${S20_INPUT:?base v1.2 input directory}")" "$dir/input"
    mkdir "$TMPDIR"
    flock "$locks/jobs/kbuild.lock" nice -n 10 python3 -Bu "$server/build_server.py" "$dir" kernel >"$dir/build.log" 2>&1
    nice -n 12 python3 -Bu "$server/build_server.py" "$dir" root "${S20_TOOLS:?pinned server5 archive}" 1800 >"$dir/root.log" 2>&1
    nice -n 12 python3 -Bu "$server/build_server.py" "$dir" package >"$dir/package.log" 2>&1
}

audit() {
    nice -n 10 python3 -Bu "$server/tests/audit.py" "$dir" "$@"
}

guest() {
    local case_name=$1
    echo "guest $case_name"
    python3 -Bu "$server/tests/guest.py" "$dir" "$case_name" >"$dir/test-$case_name.log" 2>&1
    rm -f "$dir/vm-$case_name"/{vm.rd,peer,virt.dtb}
    if [[ $case_name == radio ]]; then
        rm -f "$dir/vm-radio"/{firmware,clm,control-wire.bin}
    fi
}

meter_guest() {
    local smoke
    smoke=$(mktemp -d "$private/analysis/o1-$1-meter-XXXXXX")
    ln -s "$dir"/{candidate,input,obj-model,keys} "$smoke/"
    # Use the meter's single-channel unprivileged upload test on this exact RAM root.
    flock "$locks/vm5.lock" nice -n 10 python3 -Bu "$meter/vm_check.py" y2q "$smoke" >"$dir/test-meter.log" 2>&1
    mv "$smoke/vm-ssh" "$dir/vm-meter"
    rm -f "$dir/vm-meter"/{vm.rd,peer,virt.dtb} "$smoke"/{candidate,input,obj-model,keys}
    rmdir "$smoke"
}

check() {
    audit static >"$dir/static.log" 2>&1
    for t in lan ssh steady cooled sustained minimum expire hot missing p-readback p-changed \
             adc-hot adc-lost adc-old adc-quiet adc-stuck adc-slow adc-glitch soc-high cell-high normal freeze crash radio; do
        guest "$t"
    done
    python3 -Bu "$server/tests/receipts.py" "$dir" >"$dir/receipts.log" 2>&1
    meter_guest "$1"
    for i in 0 1 2 3 4; do
        echo "loader $i"
        python3 -Bu "$base/tests/slots.py" "$dir" "$i" >"$dir/slots-$i.log" 2>&1
    done
    audit >"$dir/audit.log" 2>&1
}

finish() {
    # Preserve server30 layout. Do not run cleanup until all receipts verify.
    audit >"$dir/audit.log" 2>&1
    python3 -Bu "$server/tests/receipts.py" "$dir" >"$dir/receipts.log" 2>&1
    grep -q '^meter PASS y2q ' "$dir/test-meter.log"
    install -m700 "$server/measure-o1" "$dir/measure"
    install -m600 "$meter/client.py" "$dir/meter-client.py"
    install -m700 "$private/outputs/idle73/sample" "$dir/sample"
    (
      cd "$dir"
      sha256sum packaged/{AP.tar.md5,pair.json} obj-{board,model}/{.config,System.map,arch/arm64/boot/Image} \
        connect.sh server5_{history,pc,keys}.py s20 duration sample measure meter-client.py >SHA256SUMS
      sha256sum -c SHA256SUMS
      cp candidate/handoff/result.json handoff-result.json
      for obj in obj-board obj-model; do
          mkdir -p "tmp/$obj/arch/arm64/boot"
          mv "$obj"/{.config,System.map} "tmp/$obj/"
          mv "$obj/arch/arm64/boot/Image" "tmp/$obj/arch/arm64/boot/"
          rm -rf "$obj"
          mv "tmp/$obj" .
      done
      rm -rf linux stock base.zst board.pp packaged/boot.img candidate/{handoff,ramfs,kernel-build,initrd.gz,board.dtb,link.h,build-id.h}
      rm -f vm-radio/{firmware,clm,control-wire.bin}
      find boards-? -mindepth 2 -type f ! -name '*.log' -delete
      find vm-* -type f \( -name vm.rd -o -name peer -o -name virt.dtb -o -name peer.c \) -delete
      sha256sum -c SHA256SUMS
    )
}

case ${2-all} in
    build) build ;;
    check) check "$1" ;;
    finish) finish ;;
    all) build; check "$1"; finish ;;
    *) echo "check=phase value=$2 limit=build,check,finish,all" >&2; exit 2 ;;
esac
