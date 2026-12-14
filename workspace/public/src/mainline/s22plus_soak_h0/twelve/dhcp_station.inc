# Only for the disposable VM's two known virtio devices.
$b mkdir -p /run
$b ln -s /network /run/net
$b touch /run/s12-lab
$b ifconfig wlan0 up
$b udhcpc -f -n -t 4 -T 3 -i wlan0 -s /network/observe >/run/events 2>&1 &
client=$!
i=0
while [ ! -f /run/sample ]; do
    i=$((i+1))
    [ "$i" -lt 100 ] && [ ! -e /run/refused ] && kill -0 "$client" || exit 1
    $b sleep .1
done
read -r addr mask gw server start end count </run/sample
[ "$addr $mask $gw $server $count" = "192.168.73.51 255.255.255.0 192.168.73.1 192.168.73.1 1" ]
[ "$((end-start))" -eq 120 ]
monitor() {
    previous=0
    expires=0
    while [ ! -e /run/refused ] && kill -0 "$client" && read -r up unused </proc/uptime; do
        now=${up%%.*}
        read -r addr mask gw server start end count </run/sample || break
        [ "$addr $mask $gw $server" = "192.168.73.51 255.255.255.0 192.168.73.1 192.168.73.1" ] || break
        [ "$start" -le "$now" ] && [ "$((end-start))" -eq 120 ] || break
        [ "$previous" -eq 0 ] || [ "$((now+30))" -lt "$expires" ] || break
        if [ "$count" -eq "$((previous+1))" ] && [ "$end" -gt "$expires" ]; then
            previous=$count
            expires=$end
            echo "H0_DHCP generation=$count start=$start end=$end now=$now" >&2
        else
            [ "$previous" -eq "$count" ] && [ "$expires" -eq "$end" ] || break
        fi
        [ "$((now+30))" -lt "$expires" ] || break
        $b sleep .25 || break
    done
    $b ifconfig wlan0 down
    $b ip addr del 192.168.73.51/24 dev wlan0
    echo "H0_DHCP revoked now=$now expires=$expires" >&2
}
$b ifconfig wlan0 "$addr" netmask "$mask" up
monitor &
