#!/bin/bash
# Entirely inside C. Keep Debian bootable without a mirror on later starts.
set -eu
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
test -r /run/server7/allow
if [[ -e /run/server7/replayed ]]; then
    dpkg --audit
    dpkg --configure -a
fi
if [[ ! -x /usr/bin/sudo ]]; then
    apt-get -o APT::Update::Error-Mode=any update
    apt-get --no-install-recommends -y install sudo
fi
audit=$(dpkg --audit 2>&1)
test -z "$audit"
apt-get check
sudo -l -U lab >/dev/null
echo SERVER7_READY >/dev/console
