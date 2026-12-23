    # Keep the original 45 polls and the independent BOOTTIME/watchdog
    # limits. One attempt on a definitive idle state. Skip scans,
    # incomplete status, handshakes, authenticated mismatch or DHCP.
    i=0
    until ap=$(matched); do
        i=$((i+1))
        if [ "$i" -eq 5 ]; then
            if /run/net/wpa_cli -s /run/wpa_supplicant -p /run/wpa_supplicant -i wlan0 status |
                "$b" awk '/^wpa_state=/{n++; idle=($0=="wpa_state=DISCONNECTED" || $0=="wpa_state=INACTIVE")}
                    END{exit !(n==1 && idle)}'; then
                status=0
                result=$(/run/net/wpa_cli -s /run/wpa_supplicant -p /run/wpa_supplicant -i wlan0 reassociate 7>&- 2>/dev/null) || status=$?
                if [ "$status" -eq 0 ] && [ "$result" != OK ]; then status=1; fi
                printf '<6>BV2 check=wifi_reassociate value=%d expected=0 attempt=1 limit=1\n' "$status" >/dev/kmsg || :
            fi
        fi
        if [ "$i" -ge 45 ]; then
            printf '<6>BV2 check=wifi_match_polls value=%d limit_exclusive=45\n' "$i" >/dev/kmsg || :
            exit 1
        fi
        "$b" sleep 1
    done
