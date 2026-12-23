# Continue under the original station namespace, without its control FD.
# Keep wpa_supplicant running. A transient disconnect gets one reassociate
# per 30 s. Only the original tuple is eligible for DHCP rebind.
(
    b=/run/net/busybox
    broken=0
    tries=0
    reconnects=0
    while :; do
        read -r addr mask gw server began ttl prev </run/lease.active
        read -r up rest </proc/uptime
        if [ "${up%.*}" -ge "$((began+ttl))" ]; then
            : >/run/lease.stop
            "$b" ip addr flush dev wlan0 || "$b" ifconfig wlan0 down || :
        fi
        ok=0
        if [ -f /run/net/virtio-model ]; then
            [ "$("$b" cat /sys/class/net/wlan0/carrier 2>/dev/null || :)" = 1 ] && ok=1
        else
            matched >/dev/null && ok=1
            read -r up rest </proc/uptime
            echo "${up%.*}" >/run/iw.next
            if [ "$ok" = 1 ] && /run/net/iw dev wlan0 link >>/run/iw.next; then
                "$b" mv /run/iw.next /run/iw.current
            else
                ok=0
                "$b" rm -f /run/iw.current
            fi
            # Reopen after a bounded rotation. The service ring is independent.
            if [ "$("$b" stat -c %s /run/wpa-root/run/wpa.log 2>/dev/null || echo 0)" -gt 524288 ]; then
                "$b" mv /run/wpa-root/run/wpa.log /run/wpa-root/run/previous.log
                /run/net/wpa_cli -s /run/wpa_supplicant -p /run/wpa_supplicant -i wlan0 relog || :
            fi
        fi
        if [ "$ok" = 0 ]; then
            : >/run/repairing
            if [ "$((tries%6))" = 0 ] && [ ! -f /run/net/virtio-model ]; then
                /run/net/wpa_cli -s /run/wpa_supplicant -p /run/wpa_supplicant -i wlan0 reassociate || :
            fi
            broken=1
            tries=$((tries+1))
        else
            if ! kill -0 "$dhcp" 2>/dev/null; then
                "$b" udhcpc -f -n -r "$addr" -t 4 -T 3 -i wlan0 -s /run/net/lease &
                dhcp=$!
            elif [ "$broken" = 1 ] || [ -e /run/lease.stop ] || [ "${up%.*}" -ge "$((began+ttl))" ]; then
                if [ "/proc/$dhcp/exe" -ef "$b" ] && "$b" tr '\000' '\n' <"/proc/$dhcp/cmdline" | "$b" grep -qx udhcpc; then
                    if [ -f /run/lease.stop ]; then
                        kill -TERM "$dhcp" || :
                    else
                        kill -USR1 "$dhcp" || :
                    fi
                fi
            fi
            if [ "$broken" = 1 ]; then
                reconnects=$((reconnects+1))
                echo "$reconnects" >/run/reconnect.next
                "$b" mv /run/reconnect.next /run/reconnects
            fi
            broken=0
            tries=0
            "$b" rm -f /run/repairing
        fi
        "$b" sleep 5
    done
) </dev/null >/dev/null 2>&1 7>&- &
