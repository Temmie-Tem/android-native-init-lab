#!/network/busybox sh
set -eu
b=/network/busybox
for f in /sys/class/net/eth*/address; do
    n=$($b cat "$f")
    a=$($b dirname "$f")
    case "$n" in
        52:54:00:22:07:01) $b ip link set "$( $b basename "$a" )" name wlan0 ;;
        52:54:00:22:07:02) $b ip link set "$( $b basename "$a" )" name usb0 ;;
        *) exit 1 ;;
    esac
done
$b ifconfig wlan0 192.168.73.51 netmask 255.255.255.0 up
