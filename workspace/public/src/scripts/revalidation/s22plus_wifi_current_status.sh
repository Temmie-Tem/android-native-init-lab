# This fixed script runs as the ordinary Android shell. The host substitutes
# one validated lowercase SHA-256 for the selected profile's SSID.
export LC_ALL=C
[ "$(/system/bin/id -u)" = 2000 ] || exit 1
# Shell variables cannot preserve NUL. Mark it unsupported in the byte stream
# before command substitution so two distinct SSIDs cannot collapse to one.
status=$({
    /system/bin/cmd wifi status 2>/dev/null
    printf '\nSTATUS_EXIT=%d\n' "$?"
} | /system/bin/tr '\000' '/') || exit 1
case "$status" in *'
STATUS_EXIT=0') ;; *) exit 1 ;; esac
parsed=$(printf '%s\n' "$status" | awk '
    /^Wifi is enabled$/ { enabled++ }
    /^Wifi is disabled$/ { disabled++ }
    /^Wifi is not connected$/ { disconnected++ }
    /^Wifi is connected to / {
        connections++
        name=substr($0,length("Wifi is connected to ")+1)
        next_info=NR+1
    }
    /^WifiInfo:/ {
        infos++
        if (NR != next_info || index($0,"WifiInfo: SSID: " name ", BSSID: ") != 1) next
        n=split($0,a,/, */)
        for (i=1;i<=n;i++) {
            if (a[i] ~ /^Supplicant state: /) { states++; completed=(a[i]=="Supplicant state: COMPLETED") }
            if (a[i] ~ /^Frequency:/) {
                freqs++
                if (a[i] ~ /^Frequency: [1-9][0-9][0-9][0-9][0-9]?MHz$/) {
                    mhz = substr(a[i],12,length(a[i])-14)
                }
            }
            if (a[i] ~ /^Security type: /) { types++; security=a[i] }
        }
    }
    END {
        if (enabled == 1 && !disabled && !disconnected && connections == 1 && infos == 1 &&
            states == 1 && completed && name ~ /^"[A-Za-z0-9._ -]+"$/ && length(name) <= 34) {
            print substr(name,2,length(name)-2)
            if (types == 1 && security == "Security type: 2") akm="psk"
            else if (types == 1 && security == "Security type: 4") akm="sae"
            else akm="unobserved"
            print akm, (freqs == 1 && mhz != "" ? mhz : "unobserved")
        } else if (!connections && !infos && ((enabled == 1 && !disabled && disconnected == 1) ||
                   (disabled == 1 && !enabled && !disconnected))) print "disconnected"
        else print "unobserved"
    }') || exit 1
frequency=unobserved
case "$parsed" in
    disconnected|unobserved) current=$parsed; security=unobserved ;;
    *) fields=${parsed##*'
'}
       security=${fields%% *}
       name=${parsed%'
'*}
       sum=$(printf '%s' "$name" | /system/bin/sha256sum) || exit 1
       sum=${sum%% *}
       case "$sum" in *[!a-f0-9]*|'') exit 1;; esac
       [ "${#sum}" = 64 ] || exit 1
       if [ "$sum" = '@SSID_SHA256@' ]; then current=match; frequency=${fields#* }; else current=different; fi ;;
esac
printf 'selected_name=%s\nsecurity=%s\nfrequency_mhz=%s\n' "$current" "$security" "$frequency"
