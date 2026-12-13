#!/run/net/busybox sh
set -eu
b=/run/net/busybox
[ "${interface-}" = wlan0 ] || exit 1
case "$1" in
    deconfig) exit 0 ;;
    bound) ;;
    *) exit 1 ;;
esac
# Install only the private connected lease. The gateway proof has no default route.
case "${ip-}:${subnet-}:${router-}" in *[!0-9.\ :]*) exit 1 ;; esac
# One-shot client. No renewal. Require coverage through the return deadline.
case "${lease-}" in ''|0*|*[!0-9]*) exit 1 ;; esac
[ "${#lease}" -le 10 ] && [ "$lease" -le 4294967295 ] && [ "$lease" -ge 825 ] || exit 1
set -- ${router-}
[ "$#" = 1 ] || exit 1
/run/net/check_lease "$ip" "$subnet" "$1" || exit 1
"$b" ifconfig wlan0 "$ip" netmask "$subnet" up
printf '%s\n' "$1" >/run/net-gateway
