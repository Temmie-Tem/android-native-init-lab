#!/bin/bash
set -eu
export LC_ALL=C
test ! -r /run/server7/allow
for cmd in apt apt-get; do
    test "$(command -v "$cmd")" = "/usr/local/bin/$cmd"
    if "$cmd" -y update >/run/late.log 2>&1; then exit 22; fi
    grep -Fq 'check=apt_window measured=closed limit=open' /run/late.log
    test "$(wc -l </run/late.log)" = 1
done
if /usr/bin/apt-get -y remove tree >/run/late.log 2>&1; then exit 23; fi
grep -Fq 'check=apt_window measured=closed limit=open' /run/late.log
test -z "$(dpkg --audit)"
tree --version >/dev/null
