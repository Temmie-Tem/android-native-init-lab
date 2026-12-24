    # Keep the donor's exact SSID, completed state, key and BSSID checks.
    # A scan, handshake or comeback is managed by the supplicant.
    control() {
        /run/net/wpa_cli -s /run/wpa_supplicant -p /run/wpa_supplicant -i wlan0 "$@" 7>&- 2>/dev/null
    }
    evidence() {
        # Never copy arbitrary event text, SSIDs, addresses or credentials.
        "$b" cat /run/wpa-root/run/wpa.log 2>/dev/null | "$b" awk -v ok="$1" -v count="$i" -v retries="$tries" -v rc="$result" '
          BEGIN {status="NA"; reason="NA"}
          /CTRL-EVENT-(AUTH|ASSOC)-REJECT / {
            for(j=1;j<=NF;j++) if($j~/^status_code=[0-9]+$/ && length($j)<=17 && substr($j,13)+0<=65535) status=substr($j,13)
          }
          /CTRL-EVENT-DISCONNECTED / {
            for(j=1;j<=NF;j++) if($j~/^reason=[0-9]+$/ && length($j)<=12 && substr($j,8)+0<=65535) reason=substr($j,8)
          }
          END {printf "<5>BV2 check=wifi_match value=%d limit=1 polls=%d retries=%d last_rc=%d status_code=%s reason=%s\n",ok,count,retries,rc,status,reason}
        ' >/dev/kmsg || :
    }
    i=0 tries=0 result=0
    until ap=$(matched); do
        i=$((i+1))
        if [ "$i" = 4 ] || [ "$i" = 10 ]; then
            if state=$(control status) && printf '%s\n' "$state" | "$b" awk '/^wpa_state=/{n++; idle=($0=="wpa_state=INACTIVE" || $0=="wpa_state=DISCONNECTED")} END{exit !(n==1 && idle)}'; then
                tries=$((tries+1))
                result=0
                reply=$(control reassociate) || result=$?
                if [ "$result" = 0 ] && [ "$reply" != OK ]; then result=1; fi
                if [ "$result" != 0 ]; then evidence 0; exit 1; fi
            fi
        fi
        # Snapshot before PID 1 can stop an unproductive association.
        if [ "$i" = 12 ]; then evidence 0; fi
        [ "$i" -lt 45 ] || exit 1
        "$b" sleep 1
    done
    if [ "$i" -lt 12 ]; then evidence 1; fi
