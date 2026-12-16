# Guest only. Never stop the firewall or the mount. Run outside the measured load.
set -eu
test "$(findmnt -n -o SOURCE /)" = /dev/vda
export SYSTEMD_COLORS=0 SYSTEMD_URLIFY=0
value() { systemctl show "$1" -p "$2" --value; }
for name in hd-web hd-collector hd-pcap nginx; do
    old=$(value "$name" MainPID)
    count=$(value "$name" NRestarts)
    test "$old" -gt 1
    systemctl kill --signal=SIGKILL --kill-whom=main "$name"
    for i in $(seq 1 30); do
        sleep 1
        new=$(value "$name" MainPID)
        if [ "$new" -gt 1 ] && [ "$new" != "$old" ] && systemctl is-active --quiet "$name"; then
            break
        fi
    done
    printf '%s old=%s new=%s before=%s after=%s\n' "$name" "$old" "$new" "$count" "$(value "$name" NRestarts)"
    systemctl is-active "$name"
done
for job in archive summary daily rotate; do
    name=hd-$job.service
    systemctl start --no-block "$name"
    for i in $(seq 1 40); do
        pid=$(value "$name" MainPID)
        if [ "$pid" -gt 1 ]; then break; fi
        sleep .1
    done
    test "$pid" -gt 1
    systemctl kill --signal=SIGKILL --kill-whom=main "$name"
    sleep 1
    echo "$name pid=$pid"
    systemctl show "$name" -p Result -p NRestarts -p ExecMainStatus -p ActiveState -p Restart
    systemctl is-active hd-"$job".timer
done
