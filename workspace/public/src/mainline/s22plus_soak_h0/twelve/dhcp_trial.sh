#!/run/net/busybox sh
# Isolated DHCP feasibility study only. No route changes or workload controls.
set -eu
umask 077
test -f /run/s12-lab || exit 1
test ! -e /run/refused || exit 1
record=/run/sample
b=/run/net/busybox
# The hook records events. A separate consumer must check freshness even during silence.
deny() {
    printf '%s\n' "$1" >/run/refused
    exit 1
}
trap 'test -e /run/refused || printf "%s\n" incomplete >/run/refused' EXIT
[ "${interface-}" = wlan0 ] || deny interface
case "$1" in
    deconfig) test ! -e "$record" || deny deconfig
              trap - EXIT
              exit 0 ;;
    bound) test ! -e "$record" || deny rebound ;;
    renew) test -f "$record" || deny missing ;;
    *) deny event ;;
esac
case "${lease-}" in ''|0*|*[!0-9]*) deny seconds ;; esac
[ "${#lease}" -le 10 ] && [ "$lease" -le 4294967295 ] && [ "$lease" -ge 120 ] || deny duration
case "${ip-}:${subnet-}:${router-}:${serverid-}" in *[!0-9.:]*) deny fields ;; esac
[ "$serverid" = "$router" ] || deny server
/run/net/check_lease "$ip" "$subnet" "$router" || deny address
IFS=' ' read -r up unused </proc/uptime
now=${up%%.*}
generation=1
if [ "$1" = renew ]; then
    IFS=' ' read -r addr mask gateway server began until generation extra <"$record"
    [ "$addr $mask $gateway $server" = "$ip $subnet $router $serverid" ] &&
        [ -z "$extra" ] || deny changed
    [ "$now" -gt "$began" ] && [ "$((now+30))" -lt "$until" ] || deny stale
    generation=$((generation+1))
fi
printf '%s %s %s %s %s %s %s\n' "$ip" "$subnet" "$router" "$serverid" "$now" "$((now+lease))" "$generation" >/run/pending
"$b" mv /run/pending "$record"
trap - EXIT
