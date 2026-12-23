# Only inside the isolated virt guest. The two ends share a QEMU hub.
set -eu
cd /resident
. ./addresses
nft -f l1.nft
ip link set eth0 name wlan0
ip netns add peer
ip link set eth1 netns peer
ip -n peer addr add "$peer/24" dev eth1
ip -n peer link set eth1 up
ip -n peer link set lo up
ip addr add "$server/24" dev wlan0
ip link set wlan0 up

# Only the new host identity persists. The self-test client lives in tmpfs.
install -d -m 0755 /run/sshd
host=/etc/ssh/ssh_host_ed25519_key
if [ ! -e "$host" ] && [ ! -e "$host.pub" ]; then
    usermod -p "*" lab
    ssh-keygen -q -t ed25519 -N '' -C vm-host -f "$host"
    sync -f /etc/ssh
    echo 'VM KEY generated'
fi
test "$(stat -c %a "$host")" = 600
test "$(ssh-keygen -y -f "$host" | cut -d' ' -f1-2)" = "$(cut -d' ' -f1-2 "$host.pub")"
ssh-keygen -q -t ed25519 -N '' -C vm-client -f /run/client
printf '[%s]:2222 %s\n' "$server" "$(cat "$host.pub")" >/run/known_hosts
echo "VM HOST $(ssh-keygen -lf "$host.pub" | cut -d' ' -f2)"
