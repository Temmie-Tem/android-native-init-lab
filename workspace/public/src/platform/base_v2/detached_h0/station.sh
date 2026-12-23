#!/bin/sh
# H0-only virtual WLAN. Network transitions are independent of local health.
set -eu
test -f /detached-vm || exit 2
. /lan
export PATH=/bin:/usr/bin:/usr/sbin:/network
wifi() { timeout -k 1 3 env LD_LIBRARY_PATH=/network/lib wpa_cli -p /run/sta -i wlan0 "$@"; }
now() { read -r stamp rest </proc/uptime; seconds=${stamp%.*}; }
stop_child() {
    test -n "$1" || return 0
    kill "$1" 2>/dev/null || :
    n=0
    while kill -0 "$1" 2>/dev/null && test "$n" -lt 10; do
        sleep .1; n=$((n+1))
    done
    kill -KILL "$1" 2>/dev/null || :
}
withdraw() {
    rm -f /run/ready
    stop_child "$listener"
    stop_child "$dhcp"
    listener= dhcp=
    /lease deconfig
}
increase() { delay=$((delay*2)); if test "$delay" -gt 60; then delay=60; fi; }
backoff() { sleep "$delay"; increase; }
if test "${1-}" = check; then
    delay=1 i=0
    while test "$i" -lt 100000; do increase; i=$((i+1)); done
    echo "H0 offline attempts=$i delay=$delay"
    test "$delay" = 60 || { echo "check=backoff value=$delay limit=60"; exit 1; }
    exit
fi
listener= radio= dhcp= delay=1
while :; do
    if test -z "$radio" || ! kill -0 "$radio" 2>/dev/null; then
        withdraw
        rm -f /run/sta/wlan0
        env LD_LIBRARY_PATH=/network/lib wpa_supplicant -Dnl80211 -i wlan0 -c /sta.conf \
            >/dev/null 2>&1 &
        radio=$!
    fi
    if ! wifi status 2>/dev/null | grep -qx wpa_state=COMPLETED; then
        withdraw
        wifi reassociate >/dev/null 2>&1 || :
        backoff
        continue
    fi
    if test -z "$dhcp"; then
        # Keep the client for T1/T2. Renew the unchanged lease without cycling SSH.
        udhcpc -f -n -i wlan0 -r "$CLIENT" -s /lease -t 3 -T 3 -p /run/udhcpc.pid \
            >/dev/null 2>&1 &
        dhcp=$!
        for n in 1 2 3 4 5 6 7 8 9 10 11 12; do
            if test -s /run/bound || ! kill -0 "$dhcp" 2>/dev/null; then break; fi
            sleep 1
        done
    fi
    now
    if ! kill -0 "$dhcp" 2>/dev/null || ! test -s /run/bound ||
       ! read -r expiry </run/bound || test "$((seconds+10))" -ge "$expiry"; then
        withdraw
        backoff
        continue
    fi
    if test -z "$listener" || ! kill -0 "$listener" 2>/dev/null; then
        /usr/sbin/sshd -D -e -o UseDNS=no -o "ListenAddress=$CLIENT" &
        listener=$!
        sleep 1
        if ! kill -0 "$listener" 2>/dev/null; then
            rm -f /run/ready
            backoff
            continue
        fi
        echo "$listener" >/run/ready
        echo "H0 associated and leased"
    fi
    delay=1
    sleep 2
done
