#!/bin/bash
set -eu
exec </dev/null >/dev/ttyAMA0 2>&1
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root DEBIAN_FRONTEND=noninteractive
test "$(stat -Lc '%d:%i' /proc/1/exe)" = "$(stat -Lc '%d:%i' /sbin/init)"
test -s /var/lib/dpkg/status
echo INSTALLED_PID1
if test -f /run/tree.deb; then
    echo BEGIN_INSTALL
    apt-get -y --no-install-recommends -o Dpkg::Use-Pty=false -o APT::Status-Fd=1 install /run/tree.deb
    echo END_INSTALL
    sync
fi
state=$(dpkg-query -W -f='${db:Status-Status}' tree 2>/dev/null || echo absent)
audit=$(dpkg --audit 2>&1) || audit=failed
test -z "$audit" && audit=clean || audit=dirty
test -x /usr/bin/tree && exe=present || exe=absent
if test "$state" = installed; then tree --version >/dev/null; fi
echo "BOOT_RESULT $state $audit $exe"
/sbin/poweroff -f
