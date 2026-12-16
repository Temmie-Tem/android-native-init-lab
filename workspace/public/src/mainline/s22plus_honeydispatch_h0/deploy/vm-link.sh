# This model has ifupdown and no running udev. Networkd left eth0 pending.
# Select exactly one link manager for the VM NIC. No gateway or resolver.
set -eu
test "$(findmnt -n -o SOURCE /)" = /dev/vda
test -d /sys/class/net/eth0
test -f /etc/network/interfaces
cat > /etc/network/interfaces.d/hd-vm <<'CONF'
auto eth0
iface eth0 inet static
    address 10.0.2.15/24
CONF
cat > /etc/systemd/network/10-vm.network <<'CONF'
[Match]
Name=eth0
[Link]
Unmanaged=yes
CONF
systemctl is-enabled networking.service
systemctl is-enabled ifupdown-wait-online.service
systemctl disable systemd-networkd-wait-online.service
if ! ip -o -4 addr show dev eth0 | grep -q 'inet 10\.0\.2\.15/24 '; then
    ifup eth0
fi
test -z "$(ip route show default)"
ip route get 10.0.2.100 | grep -q 'dev eth0'
