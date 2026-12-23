#!/bin/bash
set -euo pipefail
umask 077
here=$(realpath "$(dirname "$0")")
d=$(realpath "$1")
mode=$2
donor=$(realpath "$3")
station=$(realpath "$4")
longoff=$(realpath "$5")
export TMPDIR=$d/tmp KBUILD_BUILD_USER=lab KBUILD_BUILD_HOST=y2q KBUILD_BUILD_VERSION=1 KBUILD_BUILD_TIMESTAMP="2026-12-23 00:00:00 UTC"
src=$d/linux-$mode
obj=$d/obj-$mode
mkdir -p "$d/tmp" "$obj"
case $mode in
model) from=model-src; config=usb-model-kernel; pin=d3ec5b6feca36168af7bf876d1ec9cb9d8038352b22b8958be8835287c7190d5 ;;
board) from=candidate/linux-7.2.11; config=candidate/kernel-build; pin=4b265dae7e90f49874e2df5d635c1868ecb96db6744b063d9fbe5762c27ea168 ;;
*) exit 2 ;;
esac
df -h "$d"
if [[ ! -d $src ]]; then
    echo "$pin  $station/$config/.config" | sha256sum -c -
    cp -a "$donor/$from" "$src"
    cp -a "$station/source/$mode/." "$src/"
    cp "$station/source/bindings/y2q-trial-data.h" "$src/init/"
    cp "$station/$config/.config" "$obj/"
    # The retained reduction contains the intersection of the six stock tables.
    old=$longoff/retained/linux-6.18
    cp "$old/init/"{base.c,bandwidth.h,bindings.h,bus.h,epss.h,heap.h,model.h,off.h,rates.h,thermal.h,votes.h} "$src/init/"
    cp "$old/drivers/interconnect/qcom/osm-l3.c" "$src/drivers/interconnect/qcom/"
    echo 'obj-y += base.o' >>"$src/init/Makefile"
fi
python3 "$here/port.py" "$d" "$src" "$longoff" "$station/source/$mode" "$donor/$from"
opts=()
for x in ARM64_ERRATUM_1508412 THERMAL CPU_FREQ CPU_FREQ_DEFAULT_GOV_CONSERVATIVE INTERCONNECT_QCOM_OSM_L3 CGROUPS CGROUP_PIDS CGROUP_SCHED FAIR_GROUP_SCHED CGROUP_BPF CGROUP_CPUACCT MEMCG NAMESPACES UTS_NS PID_NS NET_NS IPC_NS POSIX_MQUEUE SYSVIPC SECCOMP SECCOMP_FILTER TMPFS_XATTR TMPFS_POSIX_ACL FANOTIFY FILE_LOCKING FHANDLE EPOLL INOTIFY_USER SIGNALFD TIMERFD EVENTFD BPF_SYSCALL RD_ZSTD RD_XZ NETFILTER NETFILTER_ADVANCED UNIX98_PTYS DEVTMPFS PROC_SYSCTL MULTIUSER ADVISE_SYSCALLS FUTEX AIO KEYS CRYPTO_USER_API_HASH AUTOFS_FS; do
    opts+=(-e "$x")
done
for x in THERMAL_OF THERMAL_NETLINK CPU_FREQ_DEFAULT_GOV_SCHEDUTIL ARM_QCOM_CPUFREQ_HW CPU_THERMAL WATCHDOG QCOM_TSENS NVMEM_QCOM_QFPROM SYSTEM_TRUSTED_KEYRING IPV6 NETFILTER_NETLINK NF_CONNTRACK NF_TABLES; do
    opts+=(-d "$x")
done
if [[ $mode == model ]]; then
    opts+=(-e VIRTIO -e VIRTIO_MMIO -e VIRTIO_NET -e NET_CORE -e SERIAL_AMBA_PL011 -e SERIAL_AMBA_PL011_CONSOLE)
fi
"$src/scripts/config" --file "$obj/.config" "${opts[@]}"
makek=(make -s -j6 -C "$src" "O=$obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
"${makek[@]}" olddefconfig
sha256sum "$obj/.config"
"${makek[@]}" Image
file "$obj/arch/arm64/boot/Image" "$obj/init/base.o" "$obj/drivers/interconnect/qcom/osm-l3.o"
