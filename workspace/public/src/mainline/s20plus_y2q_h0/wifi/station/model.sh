#!/bin/sh
export PATH=/bin
busybox mount -t devtmpfs dev /dev
busybox mount -t proc proc /proc
busybox mount -t sysfs sys /sys
busybox mount -t tmpfs run /run
echo MODEL_BEGIN
wifi broker </dev/null >/dev/null 2>&1 &
sleep 1
/lab scan && echo UNEXPECTED
/lab speed && echo UNEXPECTED
/lab ssh && echo UNEXPECTED
/lab attach
/lab attach && echo UNEXPECTED
if [ "$(cat /sys/kernel/y2q_station)" != 0 ]; then
    /lab off
    /lab off && echo UNEXPECTED
    /lab attach
    if [ "$(cat /sys/kernel/y2q_station)" != 0 ]; then
        /lab off
        /lab attach && echo UNEXPECTED
    fi
fi
if [ "$(cat /sys/kernel/y2q_station)" = 0 ]; then
    if ! grep -q 'attachonly' /proc/cmdline; then
        /lab scan
        /lab scan && echo UNEXPECTED
    fi
    if grep -q 'testlease' /proc/cmdline; then
        . /fixture.env
        /bin/lease bound >/run/lease.log 2>&1 && [ "$(cat /run/gateway)" = "$router" ] && echo MODEL_LEASE
        interface=usb0 /bin/lease bound >>/run/lease.log 2>&1 || echo MODEL_WRONG_LINK_DENIED
    fi
    if grep -q 'negative' /proc/cmdline; then
        /lab join
        [ ! -e /run/link ] || echo MODEL_CONTROL_PATH
        grep -q '^wpa_state=' /run/link && echo MODEL_STATUS_REPLY
    fi
    /lab off
    /lab off && echo UNEXPECTED
    /lab attach && echo UNEXPECTED
fi
echo MODEL_DONE
/stop
sleep 50
