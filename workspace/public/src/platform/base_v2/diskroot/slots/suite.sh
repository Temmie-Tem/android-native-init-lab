#!/bin/bash
set -eu
test "$(id -u)" = 1000
echo SUITE_LOGIN
packages=(@PACKAGES@)
case @MODE@ in
home-test)
    test "$PWD" = "$HOME"
    mkdir "$HOME/projects"
    echo stored > "$HOME/projects/readme"
    mkdir -p "$HOME/.config/demo"
    echo setting > "$HOME/.config/demo/options"
    test ! -e /slot/enroll
    echo HOME_OK ;;
remove-test|verify-test)
    test "$(cat ~/projects/readme)" = stored
    test "$(cat ~/.config/demo/options)" = setting
    echo HOME_RESTORED ;;
one)
    apt update
    apt install tree
    tree --version ;;
idle) echo NO_PACKAGE_JOB ;;

nginx)
    [[ $https_proxy = http://*:3143 ]]
    code=0
    /run/s4/wrong || code=$?
    test "$code" = 125
    if apt update; then exit 2; fi
    echo WEB_SHELL_OK ;;
lan|restore|disabled|stop)
    dpkg-query -W lighttpd
    test ! -e /slot/control
    if apt publish lighttpd 80; then exit 2; fi ;;
batch|cut)
    apt update
    echo SIGNED_INDEX_OK
    if [[ @MODE@ == batch ]]; then
    for name in git python3-pip nginx gcc vim; do
        APT_CONFIG=/run/s4/apt.conf apt-get -s --no-install-recommends install "$name" > /tmp/solve
        grep -q "^Inst $name " /tmp/solve
        echo PLAN_ONLY "$name"
    done
    fi
    apt install "${packages[@]}"
    for name in "${packages[@]}"; do
        test "$(dpkg-query -W -f='${db:Status-Status}' "$name")" = installed
        echo INSTALLED "$name"
    done
    nano --version | head -1
    tree --version
    htop --version
    curl --version | head -1
    strace --version | head -1
    cpio --version | head -1
    dbus-daemon --version | head -1
    apt service cron
    apt service stop
    apt remove tree
    test ! -e /usr/bin/tree
    echo saved > ~/vm-demo
    echo BATCH_PASS ;;
again)
    test "$(cat ~/vm-demo)" = saved
    nano --version
    test ! -e /usr/bin/tree
    apt service nginx
    curl --fail --silent http://localhost:8088/ready | grep 'slot ready'
    apt service stop
    apt install tree
    tree --version
    echo REPEAT_PASS ;;
firmware)
    apt update
    apt install wireless-regdb ;;
failure)
    apt install s4-fixture ;;
rollback)
    apt rollback ;;
resume)
    test ! -e /usr/bin/nano
    test ! -e /var/lib/dpkg/info/s4-fixture.postinst
    test ! -e /usr/lib/firmware/regulatory.db
    test -z "$(dpkg --audit)"
    test "$(dpkg-query -W -f='${Version}' zlib1g)" = '1:1.3.dfsg+really1.3.1-1+b1'
    echo CLEAN_FALLBACK ;;
upgrade|reject)
    apt update
    before=$(dpkg-query -W -f='${Version}' zlib1g)
    apt upgrade
    after=$(dpkg-query -W -f='${Version}' zlib1g)
    dpkg --compare-versions "$after" gt "$before"
    echo UPGRADE_OK "$before" "$after"
    if [[ @MODE@ = reject ]]; then apt rollback; fi ;;
esac
