#!/bin/bash
set -eu
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
phase=$(cat /run/scenario)
trap 'echo "CHECK command_line=$LINENO value=$? limit=0"' ERR
echo "USERSPACE $phase pid1=$(cat /proc/1/comm)"
test "$(cat /proc/1/comm)" = systemd
for unit in systemd-journald ssh cron systemd-user-sessions; do
    if ! systemctl is-active "$unit"; then
        journalctl -b -u "$unit" -n 12 --no-pager || :
        echo "CHECK command_line=$LINENO value=inactive limit=active"
        exit 1
    fi
done
for path in /dev/watchdog0 /dev/sda1 /dev/sdb /sys/kernel /wifi.key /slot.key /etc/ssh/enroll /operator.seed /debian /dev/sda /dev/sda41 /dev/watchdog /sys/class/power_supply /sys/fs/cgroup/ram /sys/module /disk; do
    if [[ -e $path ]]; then
        echo "CHECK command_line=$LINENO path=$path value=visible limit=absent"
        exit 1
    fi
done
test "$(awk 'NR==1{print $2}' /proc/1/uid_map)" -gt 0
if (echo max >/sys/fs/cgroup/memory.max) 2>/dev/null; then
    echo "CHECK command_line=$LINENO memory.max value=writable limit=denied"
    exit 9
fi
test "$(id -u)" = 0
test ! -w /proc/sys/kernel/sysrq
test ! -w /proc/sysrq-trigger
if timeout 2 bash -c 'exec 3<>/dev/tcp/$1/2223' _ "$(cat /etc/ram-gateway)" 2>/dev/null; then
    echo "CHECK command_line=$LINENO rescue value=reachable limit=blocked"
    exit 9
fi
/usr/local/bin/root-check
echo "ISOLATION_OK"
case "$phase" in
  cut|test)
    getent ahostsv4 mirror.test >/dev/null
    echo DNS_OK
    # The same VM mirror answers on a LAN alias and a global alias.
    # DNS on the LAN works, but only the global alias may serve HTTP.
    lan=$(awk '/^nameserver/{print $2;exit}' /etc/resolv.conf)
    if timeout 2 bash -c 'exec 3<>/dev/tcp/$1/80' _ "$lan" 2>/dev/null; then
        echo "CHECK command_line=$LINENO private_http value=reachable limit=blocked"
        exit 9
    fi
    echo PRIVATE_HTTP_BLOCKED
    apt-get -o Acquire::Retries=0 update
    test -s /var/lib/apt/lists/mirror.test_dists_trixie_InRelease
    echo SIGNED_INDEX_OK
    apt-get -s --no-install-recommends install sudo >/run/sudo-plan
    grep -q '^Inst sudo ' /run/sudo-plan
    echo SUDO_PLAN_ONLY
    test "$(apt-cache policy linux-image-arm64 | awk '/Candidate:/{print $2}')" = '(none)'
    echo KERNEL_PIN_OK
    apt-get -y --no-install-recommends -o Dpkg::Use-Pty=false -o APT::Status-Fd=1 install tree dbus-daemon
    ;;
  recover)
    echo RECOVERY_BEGIN
    dpkg --audit
    dpkg --configure -a
    apt-get -y --no-install-recommends -o Dpkg::Use-Pty=false --fix-broken install tree dbus-daemon
    ;;
esac
if [[ $phase != smoke && $phase != offline ]]; then
    audit=$(dpkg --audit 2>&1)
    test -z "$audit"
    for pkg in tree dbus-daemon; do
        test "$(dpkg-query -W -f='${Status}' "$pkg")" = 'install ok installed'
    done
    apt-get check
    tree --version
    systemctl start lab-bus
    systemctl is-active lab-bus
    for i in {1..30};do test ! -S /run/demo-bus || break; sleep 1;done
    test -S /run/demo-bus
    if [[ $phase = restart ]]; then
        test "$(cat /home/lab/saved)" = persistent
        test "$(stat -c %s /home/lab/large)" -gt 2147483648
        echo DISK_RESTART_OK
    fi
    echo PACKAGES_OK
fi
echo "SERVER_READY $phase"
if [[ $phase = restart ]]; then
    while [[ ! -e /home/lab/flood ]]; do sleep 1; done
    sleep 2
    echo FLOOD_STARTED
    exec /usr/local/bin/pressure
fi
