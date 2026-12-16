# Run only through the private console after recording SysV runlevel and inventory.
set -eu
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
test "$(findmnt -n -o SOURCE /)" = /dev/vda
test "$(readlink /proc/1/exe)" = /usr/sbin/init
test "$(runlevel | cut -d' ' -f2)" = 2
ip link set eth0 up
ip addr replace 10.0.2.15/24 dev eth0
echo 'deb http://10.0.2.100/debian trixie main' > /run/vm.list
apt_vm() {
    apt-get -o Dir::Etc::sourcelist=/run/vm.list -o Dir::Etc::sourceparts=- \
        -o Acquire::Languages=none -o Acquire::http::Pipeline-Depth=0 \
        -o Acquire::Retries=1 -o APT::Install-Recommends=false "$@"
}
apt_vm update --error-on=any
set -- install systemd-sysv sysvinit-core- python3 nginx nftables tcpdump logrotate
apt_vm -s "$@" > /run/plan
test "$(awk '/^Remv /{print $2}' /run/plan | sort | xargs)" = "initscripts insserv startpar sysv-rc sysvinit-core"
grep -q '^Inst systemd-sysv ' /run/plan
test "$(findmnt -n -o SOURCE /)" = /dev/vda
test ! -e /usr/sbin/policy-rc.d
trap 'rm -f /usr/sbin/policy-rc.d' EXIT
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
df -B1 /
apt_vm -y --allow-remove-essential -o APT::Keep-Downloaded-Packages=true "$@"
dpkg --audit
du -sb /var/cache/apt/archives /var/lib/apt/lists
find /var/cache/apt/archives -name '*.deb' -printf '%s\n' | awk '{s+=$1}END{print NR,s}'
readlink -f /sbin/init
sync
df -B1 /
