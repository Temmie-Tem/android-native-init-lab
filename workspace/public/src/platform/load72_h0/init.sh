#!/network/busybox sh
set -eu
b=/network/busybox
$b mount -t devtmpfs devtmpfs /dev
exec </dev/ttyAMA0 >/dev/ttyAMA0 2>&1
trap '$b poweroff -f' EXIT
$b mount -t proc proc /proc
$b mount -t sysfs sysfs /sys
echo 1 >/proc/sys/net/ipv6/conf/all/disable_ipv6
$b ip link set eth0 name wlan0
read -r mode </mode
read -r boot </proc/sys/kernel/random/boot_id
echo "LOAD72_BOOT $boot"
if [ "$mode" = off ]; then /peer; else /peer "--$mode"; fi
echo LOAD72_DONE
