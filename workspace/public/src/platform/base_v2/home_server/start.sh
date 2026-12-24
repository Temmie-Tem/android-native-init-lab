#!/bin/bash
# First boot of C. The trusted .deb is on the read-only RAM view.
set -euo pipefail
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
trap 'echo "check=start_line_$LINENO measured=$? limit=0" >/dev/console' ERR
test -r /run/server7/allow
for pair in cert.pem:certs/ca-certificates.crt certs:certs openssl.cnf:openssl.cnf private:private; do
    dst=/etc/ssl/${pair#*:}
    link=/usr/lib/ssl/${pair%:*}
    if [[ ! -L $link || ! $link -ef $dst ]]; then
        echo "check=${pair%:*} measured=missing_or_wrong limit=$dst" >/dev/console
        exit 1
    fi
done
test -s /usr/lib/ssl/cert.pem
# Observe only. dpkg --audit can be empty after an interrupted status
# update, so also check its numbered journal and nonterminal states.
if ! audit=$(dpkg --audit 2>&1) || [[ -n $audit ]] ||
   compgen -G '/var/lib/dpkg/updates/[0-9]*' >/dev/null ||
   ! dpkg-query -W -f='${db:Status-Status}\n' |
        awk '/^(half-installed|unpacked|half-configured|triggers-awaited|triggers-pending)$/ { bad=1 } END { exit bad }'; then
    echo 'Package operation interrupted. Inspect dpkg --audit. With authorization run sudo dpkg --configure -a.' >/run/repair-needed
    echo SERVER7_DPKG_PENDING >/dev/console
    exit 0
fi
if [[ -f /run/server7/first ]] && ! dpkg-query -W -f='${Status}\n' sudo 2>/dev/null | grep -qx 'install ok installed'; then
    dpkg --install /run/server7/sudo.deb
fi
audit=$(dpkg --audit 2>&1)
test -z "$audit"
apt-get check
sudo -l -U lab >/dev/null
echo SERVER7_READY >/dev/console
