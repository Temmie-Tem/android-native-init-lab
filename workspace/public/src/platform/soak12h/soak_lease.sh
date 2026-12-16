#!/network/busybox sh
set -eu
b=/run/net/busybox
fail() { : >/run/lease.stop; exit 1; }
event() { printf '%s' "$1" >&7 && IFS= read -r reply <&7 && [ "$reply" = "$1" ] || fail; }
[ "$interface" = wlan0 ] || fail
case "$1" in
    deconfig) [ ! -e /run/lease.active ] || fail; exit 0 ;;
    bound) [ ! -e /run/lease.active ] || fail; event o ;;
    renew) [ -f /run/lease.active ] || fail ;;
    *) fail ;;
esac
case "${lease-}" in ''|0*|*[!0-9]*) fail ;; esac
[ "${#lease}" -le 6 ] && [ "$lease" -ge 120 ] && [ "$lease" -le 604800 ] || fail
case "${ip-}:${subnet-}:${router-}:${serverid-}" in *[!0-9.:]*) fail ;; esac
[ "$router" = "$serverid" ] && /run/net/check_lease "$ip" "$subnet" "$router" || fail
read -r up rest </proc/uptime
now=${up%.*}
gen=1
if [ "$1" = bound ]; then
    event l
    "$b" ifconfig wlan0 "$ip" netmask "$subnet" up || fail
    /init --check-lease "$ip" || fail
    event i
else
    read -r addr mask gw server began ttl prev </run/lease.active || fail
    [ "$addr $mask $gw $server" = "$ip $subnet $router $serverid" ] &&
        [ "$now" -lt "$((began+ttl))" ] && /init --check-lease "$ip" || fail
    gen=$((prev+1))
fi
printf '%s %s %s %s %s %s %s\n' "$ip" "$subnet" "$router" "$serverid" "$now" "$lease" "$gen" >/run/new-lease || fail
"$b" mv /run/new-lease /run/lease.active || fail
if [ "$1" = bound ]; then printf '%s\n' "$router" >/run/net-gateway; fi
