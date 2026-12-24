    # Keep the original one-shot radio attach, scan and WPA2 check.
    matched() {
        wpa_cli -s /run -p /run/wpa_supplicant -i wlan0 status >/run/link &&
            grep -qx 'wpa_state=COMPLETED' /run/link && grep -qx 'key_mgmt=WPA2-PSK' /run/link
    }
    /bin/busybox udhcpc -f -n -t 4 -T 3 -i wlan0 -s /bin/lease >/dev/null 2>&1 &
    dhcp=$!
    i=0
    while [ ! -s /run/gateway ]; do
        i=$((i+1))
        [ "$i" -le 20 ] && kill -0 "$dhcp" || exit 36
        sleep 1
    done
    echo joined >/run/station-state
    . /repair.sh
    exit 39
