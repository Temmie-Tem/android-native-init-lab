# Only the coordinator receives a result. A queued success cannot renew it.
test "$(readlink /proc/1/exe)" = /usr/lib/systemd/systemd
states=$(systemctl is-active resident.target resident-keys.service resident-ssh.service \
    resident-http.service systemd-journald.service || :)
if [ "$(echo "$states" | grep -cx active)" != 5 ]; then
    echo "$states" | grep -qx failed && exit 1
    exit 10
fi
[ -s /run/sshd.pid ] && [ -s /run/http.pid ] || exit 10
test "$(ssh -F /dev/null -p 2222 -i /run/self -o BatchMode=yes -o IdentitiesOnly=yes \
    -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/run/known_hosts \
    -o ConnectTimeout=2 lab@localhost id -u)" = 1000
wget -q -T 2 -O /run/check http://localhost:8081/
printf 'resident-ok\n' | cmp - /run/check
