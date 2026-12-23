#!/bin/sh
# QEMU-only anonymous test network. No external NIC or boot loader.
set -eu
test "$$" = 1 && test -f /detached-vm || exit 2
b=/network/busybox
$b mount -t devtmpfs none /dev
exec </dev/null >/dev/ttyAMA0 2>&1
export PATH=/bin:/usr/bin:/usr/sbin:/network
$b --install -s /bin
trap 'echo "DETACHED FAIL rc=$?"; poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t tmpfs -o size=8m,nodev,nosuid tmpfs /run
mkdir /run/sshd /run/sta /run/ap /dev/pts
mount -t devpts none /dev/pts
chmod 755 / /run/sshd /home /home/lab /network /bin /usr /usr/bin
chmod 644 /client.pub
chown 1000:1000 /home/lab
. /lan
/model /rows
for m in libarc4 libgf128hash ctr ccm gcm rfkill cfg80211 mac80211; do
    insmod /mods/$m.ko || { echo "module=$m"; dmesg | tail -8; exit 1; }
done
insmod /mods/mac80211_hwsim.ko radios=2 || { dmesg | tail -10; exit 1; }
echo "H0 radios loaded"
unshare -n sh -c 'touch /run/peer; exec sleep 230' &
peer=$!
while ! test -e /run/peer; do sleep .1; done
remote() { nsenter -t "$peer" -n "$@"; }
wifi() { env LD_LIBRARY_PATH=/network/lib "$@"; }
wifi iw phy phy1 set netns "$peer"
remote ip link set lo up
remote ip addr add "$AP/24" dev wlan1
remote ip link set wlan1 up
remote udhcpd -f -a 10 /leases >/dev/null 2>&1 &
ap_on() {
    remote env LD_LIBRARY_PATH=/network/lib wpa_supplicant -Dnl80211 -i wlan1 -c /ap.conf >/dev/null 2>&1 &
    ap_pid=$!
}
login() {
    remote timeout -k 1 25 /usr/bin/ssh -F /dev/null -oBatchMode=yes -oIdentityAgent=none \
        -oIdentitiesOnly=yes -oHostKeyAlias=vm -oUserKnownHostsFile=/known -oConnectTimeout=5 \
        -oStrictHostKeyChecking=yes -i /client -p 2222 "lab@$CLIENT" 'id -u' > /run/id
    result=$(cat /run/id)
    test "$result" = 1000 || { echo "check=uid value=$result limit=1000"; exit 1; }
    echo "H0 key login passed"
}
wait_link() {
    elapsed=0
    while ! test -e /run/ready; do
        if test "$elapsed" -ge 45; then
            echo "check=vm_wait value=$elapsed limit=45"
            kill -0 "$manager" || echo "check=station_alive value=0 limit=1"
            exit 1
        fi
        elapsed=$((elapsed+1)); sleep 1
    done
}
ip link set lo up
/station check
# Synthetic local progress, independent of the AP and any clients.
( n=0; while :; do n=$((n+1)); echo "$n" >/run/next; mv /run/next /run/tick; sleep 1; done ) &
/station &
manager=$!
sleep 4
test -s /run/tick && ! test -e /run/ready || { echo "check=local_first value=0 limit=1"; exit 1; }
echo "H0 local service running before AP"
ap_on
wait_link
login
first=$(cat /run/ready)
bound=$(cat /run/bound)
kill -USR1 "$(cat /run/udhcpc.pid)"
n=0
while test "$(cat /run/bound)" = "$bound" && test "$n" -lt 14; do n=$((n+1)); sleep 1; done
test "$(cat /run/bound)" -gt "$bound" && test "$first" = "$(cat /run/ready)" ||
    { echo "check=renew_same_listener value=0 limit=1"; exit 1; }
echo "H0 DHCP renewed without listener restart"
before=$(cat /run/tick)
remote env LD_LIBRARY_PATH=/network/lib wpa_cli -p /run/ap -i wlan1 terminate >/dev/null
wait "$ap_pid" || :
n=0
while test -f /run/ready && test "$n" -lt 25; do n=$((n+1)); sleep 1; done
test ! -f /run/ready || { echo "check=withdraw_s value=$n limit=25"; exit 1; }
sleep 5
if ip -4 addr show dev wlan0 | grep -q 'inet '; then
    echo "check=stale_address value=1 limit=0"; exit 1
fi
after=$(cat /run/tick)
test "$after" -gt "$before" || { echo "check=local_progress value=$after limit_gt=$before"; exit 1; }
kill -0 "$manager"
echo "H0 AP lost, lease withdrawn, local progress continued"
ap_on
wait_link
login
echo "H0 returned without USB or reboot"
echo "DETACHED PASS"
trap - EXIT
poweroff -f
