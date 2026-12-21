#!/network/busybox sh
# RAM fixture on QEMU virt only. All USB endpoints below belong to dummy_hcd.
set -eu
b=/network/busybox
$b mount -t devtmpfs devtmpfs /dev
exec </dev/ttyAMA0 >/dev/ttyAMA0 2>&1
$b mount -t proc proc /proc
$b mount -t sysfs sysfs /sys
read -r id </proc/sys/kernel/random/boot_id
echo "L1 boot $id"
read -r mode
case "$mode" in
    direct) f=1 ;; soft) f=2 ;;
    stream|unread|absent) f=0 ;;
    *) exit 1 ;;
esac
cd /proc/sys/kernel
for k in panic watchdog watchdog_thresh watchdog_cpumask soft_watchdog nmi_watchdog softlockup_panic hardlockup_panic hung_task_panic hung_task_timeout_secs; do
    echo "L1 $k=$($b cat "$k")"
done
if [ "$f" = 0 ]; then
    $b insmod /fault.ko fault=0  # independent PL011 panic observer only
fi
$b insmod /dummy_hcd.ko
$b insmod /cdc-acm.ko
if [ "$mode" = absent ]; then
    echo 0 >/sys/bus/usb/devices/usb1/authorized_default
fi
$b taskset 1 /bind
$b cat /proc/cmdline /proc/consoles
if [ "$mode" = absent ]; then
    # Withhold SET_CONFIGURATION, then drop the simulated link altogether.
    $b sleep 1
    [ "$($b cat /sys/bus/usb/devices/1-1/authorized)" = 0 ]
    echo disconnect >/sys/class/udc/dummy_udc.0/soft_connect
    [ ! -c /dev/ttyACM0 ]
    echo "ACM offline"
else
    for i in $($b seq 1 50); do
        [ -c /dev/ttyACM0 ] && break
        $b usleep 100000
    done
    [ -c /dev/ttyACM0 ]
    for n in /sys/bus/usb/devices/1-1:1.*; do
        echo "USB ${n##*.} $($b cat "$n/bInterfaceClass") $($b cat "$n/bInterfaceSubClass")"
    done
fi
if [ "$f" = 0 ]; then
    exec /proof "$mode" "$id"
fi
# Optional deliberate L1 fault controls, never part of the board or lifecycle run.
/proof relay &
$b sleep 1
echo "<6>ACM ready $id" >/dev/kmsg
read -r go
[ "$go" = go ]
echo "L1 induce $mode"
$b taskset 2 $b insmod /fault.ko fault="$f"
echo "L1 failure no panic"
