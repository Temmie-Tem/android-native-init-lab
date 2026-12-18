#!/network/busybox sh
set -eu
b=/network/busybox
$b mount -t devtmpfs devtmpfs /dev
exec </dev/ttyAMA0 >/dev/ttyAMA0 2>&1
$b mount -t proc proc /proc
$b mount -t sysfs sysfs /sys
read -r id </proc/sys/kernel/random/boot_id
echo "L1 boot $id"
# One host-supplied token. A second boot never gets a fault token.
read -r mode
case "$mode" in
    direct|soft|hard)
        cd /proc/sys/kernel
        for k in panic watchdog watchdog_thresh watchdog_cpumask soft_watchdog nmi_watchdog softlockup_panic hardlockup_panic hung_task_panic hung_task_timeout_secs; do
            v=$($b cat "$k")
            echo "L1 $k=$v"
        done
        case "$mode" in direct) f=1 ;; soft) f=2 ;; hard) f=3 ;; esac
        echo "L1 induce $mode"
        $b insmod /fault.ko fault="$f"
        echo "L1 failure no panic"
        ;;
    network) /network-test ;;
esac
$b poweroff -f
