#!/bin/sh
# Virtual AP only. Never evaluate DHCP strings as commands.
set -eu
test -f /detached-vm || exit 2
. /lan
invalidate() {
    rm -f /run/ready /run/bound
    ip addr flush dev wlan0 || ip link set wlan0 down
}
case "$1" in
deconfig|nak) invalidate ;;
bound|renew)
    if test "$interface" != wlan0 || test "${ip-}" != "$CLIENT" ||
       test "${subnet-}" != "$MASK" || test "${serverid-}" != "$AP"; then
        echo "check=fixture_tuple value=0 limit=1" >/dev/ttyAMA0
        invalidate
        exit 1
    fi
    case "${lease-}" in
        ''|*[!0-9]*) echo "check=lease_decimal value=0 limit=1" >/dev/ttyAMA0
                     invalidate; exit 1;;
    esac
    # Lab policy only. Leave time to withdraw if the client stops renewing.
    if test "$lease" -lt 30; then
        echo "check=fixture_lease_s value=$lease limit=30" >/dev/ttyAMA0
        invalidate
        exit 1
    fi
    read -r now rest </proc/uptime
    ip addr replace "$CLIENT/24" dev wlan0 || { invalidate; exit 1; }
    echo "$((${now%.*}+lease))" >/run/bound.new
    mv /run/bound.new /run/bound
    ;;
esac
