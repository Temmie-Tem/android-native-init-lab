# Continuation of the detached guest's radio setup. Only inside the VM.
test "$$" = 1 && test -f /detached-vm || exit 2
trap 'echo "RADIO FAIL stage=$stage rc=$?"; poweroff -f' EXIT
stage=setup
mount -t debugfs none /sys/kernel/debug
group=$(find /sys/kernel/debug -name group | grep '/hwsim/group$' | grep -v phy1 | head -1)
test -w "$group"
mkdir -p /run/wpa_supplicant /run/wpa-root/run
ln -s /network /run/net
export LD_LIBRARY_PATH=/network/lib
remote hostapd -B -f /run/hostap.log /ap.conf
apctl() { remote hostapd_cli -p /run/ap -i wlan1 "$@"; }
sta() { wpa_cli -s /run/wpa_supplicant -p /run/wpa_supplicant -i wlan0 "$@"; }
start() {
    ip link set wlan0 up
    wpa_supplicant -B -i wlan0 -D nl80211 -c /sta.conf -f /run/wpa-root/run/wpa.log
}
mac=$(cat /sys/class/net/wlan0/address)
held() { apctl sta "$mac" | grep '^flags=.*AUTHORIZED' | grep -q MFP; }
bounded() {
    n=0
    until "$@"; do
        n=$((n+1))
        test "$n" -lt 90 || { echo "check=$stage value=$n limit=90"; exit 1; }
        sleep .1
    done
}
join() {
    starttime=$(cut -d. -f1 /proc/uptime)
    . /join
    bounded held
    udhcpc -n -q -t 3 -T 1 -i wlan0 -s /lease >/run/dhcp.log 2>&1
    ping -c 1 -I wlan0 -w 2 "$AP" >/dev/null
    test "$(matched)" = "$ap"
    elapsed=$(($(cut -d. -f1 /proc/uptime)-starttime))
    echo "H0 $stage associated DHCP echo seconds=$elapsed"
    /leave
    bounded gone
    rm /run/restart-leaving
    echo "H0 $stage AP cleared"
}
gone() { test "$(apctl sta "$mac")" = FAIL; }
stage=first
start
bounded held
# The old STA disappears out of range. Keep hostapd and its PMF state.
echo 0 >"$group"
sta terminate | grep -qx OK
bounded test ! -S /run/wpa_supplicant/wlan0
ip link set wlan0 down
: >/run/wpa-root/run/wpa.log
start
sleep .5
stage=stale
test "$(cat /sys/class/net/wlan0/address)" = "$mac"
held
echo 'H0 stale PMF association retained'
echo 1 >"$group"
join
stage=late
apctl disable | grep -qx OK
: >/run/wpa-root/run/wpa.log
# Deliberately disconnected. The real bootstrap must schedule reassociation.
( sleep 5; apctl enable | grep -qx OK && echo 'H0 late AP enabled' ) &
join
test "$tries" -ge 1
dmesg | grep 'BV2 check=wifi_match'
echo 'RADIO PASS'
trap - EXIT
poweroff -f
