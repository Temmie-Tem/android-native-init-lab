#!/network/busybox sh
set -eu
b=/network/busybox
for f in /sys/class/net/eth*/address; do
    read -r n <"$f"
    name=$("$b" basename "$("$b" dirname "$f")")
    case "$n" in
        52:54:00:22:07:01) "$b" ip link set "$name" name wlan0 ;;
        52:54:00:22:07:02) "$b" ip link set "$name" name usb0 ;;
        *) exit 1 ;;
    esac
done
"$b" ifconfig usb0 172.31.246.2 netmask 255.255.255.252 up
