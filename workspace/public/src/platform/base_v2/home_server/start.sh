#!/bin/bash
# First boot of C. The trusted .deb is on the read-only RAM view.
set -eu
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
if [[ -e /run/server7/replayed ]]; then
    # Separate Wants= unit. No ssh.service dependency, even on timeout.
    if timeout -k 3s 60s dpkg --configure -a; then
        echo SERVER7_REPAIR_OK >/dev/console
    else
        rc=$?
        echo "check=replay_dpkg measured=$rc limit=0" | tee /run/repair-failed >/dev/console
        exit "$rc"
    fi
fi
if ! dpkg-query -W -f='${Status}\n' sudo 2>/dev/null | grep -qx 'install ok installed'; then
    dpkg --install /run/server7/sudo.deb
fi
audit=$(dpkg --audit 2>&1)
test -z "$audit"
apt-get check
sudo -l -U lab >/dev/null
echo SERVER7_READY >/dev/console
