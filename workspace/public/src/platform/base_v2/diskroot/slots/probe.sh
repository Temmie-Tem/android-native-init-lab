# VM-only read-only admission probe. No network method is dispatched.
set -euo pipefail
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root APT_CONFIG=/run/apt.conf
test -s /var/lib/dpkg/status
test -s /usr/share/keyrings/debian-archive-keyring.gpg
test -s /etc/ssl/certs/ca-certificates.crt
test -x /usr/bin/sqv
test "$(id -u _apt)" = 42
test "$(dpkg-query -W -f='${db:Status-Status}\n' | grep -cx installed)" -ge 131
audit=$(dpkg --audit 2>&1)
test -z "$audit"
if test -f /run/expect-tree; then
    test "$(dpkg-query -W -f='${db:Status-Status} ${Version}' tree)" = 'installed 2.2.1-1'
    tree --version
else
    test ! -e /usr/bin/tree
fi
apt-cache policy >/dev/null
apt-config dump | grep '^Acquire::https::Verify-Host "true";' >/dev/null
apt-get --print-uris update | grep 'InRelease'
echo POLICY_OK
