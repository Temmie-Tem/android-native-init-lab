#!/bin/bash
set -euo pipefail
export LC_ALL=C PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root DEBIAN_FRONTEND=noninteractive
export APT_CONFIG=/run/s4/apt.conf
check() {
    if ! "$@"; then printf 'check=%s measured=failure expected=success\n' "$1" >&2; exit 20; fi
}
audit() {
    local issues
    issues=$(dpkg --audit 2>&1)
    if test -n "$issues"; then echo "check=dpkg_audit measured=${#issues} expected=0" >&2; exit 21; fi
}
case "$1" in
probe)
    check test -s /var/lib/dpkg/status
    check test -x /usr/bin/sqv
    check test -s /etc/ssl/certs/ca-certificates.crt
    check test -s /usr/share/keyrings/debian-archive-keyring.gpg
    check test "$(id -u _apt)" = 42
    check test "$(id -u lab)" = 1000
    audit
    if test -e /usr/bin/tree; then
        check test "$(dpkg-query -W -f='${db:Status-Status} ${Version}' tree)" = 'installed 2.2.1-1'
        check /usr/bin/tree --version
    elif dpkg-query -W tree >/dev/null 2>&1; then
        echo 'check=tree_binary measured=absent expected=installed' >&2; exit 22
    fi ;;
update)
    audit
    apt-get update ;;
install)
    audit
    if test -x /usr/bin/tree; then exec /usr/bin/tree --version; fi
    deb=/var/cache/apt/archives/tree_2.2.1-1_arm64.deb
    if test -e /run/s4/tree.deb; then
        deb=/run/s4/tree.deb
    else
        apt-get -y --no-remove --no-install-recommends --no-upgrade --download-only install tree=2.2.1-1
    fi
    printf '%s  %s\n' 5cbe57d830e015571ee86d8b64177978371fca0c5c4ce555ba40c129ee9b87a0 "$deb" | sha256sum -c -
    # No implicit dependency, service or kernel transaction.
    plan=$(apt-get -s --no-remove --no-install-recommends --no-upgrade install "$deb")
    check test "$(awk '/^(Inst|Remv) /{print $1,$2}' <<<"$plan")" = 'Inst tree'
    echo BEGIN_INSTALL
    apt-get -y --no-remove --no-install-recommends --no-upgrade -o Dpkg::Use-Pty=false -o APT::Status-Fd=1 install "$deb"
    echo END_INSTALL
    audit
    check /usr/bin/tree --version ;;
*) exit 2 ;;
esac
