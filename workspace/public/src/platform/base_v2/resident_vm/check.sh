# Called only by the early coordinator. No command channel to the host.
set -eu
if [ "$1" = inject ]; then
    case "$(cat /proc/cmdline)" in
        *fault=hung*)
            # PID 1 ignores a plain SIGSTOP. Freeze just its cgroup.
            cd /sys/fs/cgroup
            mkdir test-hang
            echo 1 >test-hang/cgroup.procs
            echo 1 >test-hang/cgroup.freeze
            while ! grep -qx 'frozen 1' test-hang/cgroup.events; do sleep .05; done
            test "$(cat test-hang/cgroup.procs)" = 1
            echo 'VM FROZEN pid=1' ;;
        *fault=network*)
            ip -n peer link set eth1 down
            echo 'VM PEER down' ;;
        *fault=readonly*)
            mount -o remount,bind,ro /
            echo 'VM ROOT readonly' ;;
        *fault=restart*)
            echo 'VM STOP after reboot check'
            exit 11 ;;
    esac
    exit 0
fi

[ -S /run/systemd/private ] || exit 10
test "$(readlink /proc/1/exe)" = /usr/lib/systemd/systemd
test "$(hostname)" = s22-resident
units='resident.target resident-link.service resident-time.service resident-ssh.service resident-http.service systemd-journald.service'
states=$(systemctl is-active $units || :)
if [ "$(echo "$states" | grep -cx active)" != 6 ]; then
    if echo "$states" | grep -qx failed; then
        echo 'VM UNIT failed'
        exit 1
    fi
    exit 10
fi
[ -e /run/time.log ] && grep -q '^L1 NTP step_us=' /run/time.log || exit 10
. /resident/addresses
# A live listener alone is insufficient. Use the other NIC and a pinned key.
test "$(ip netns exec peer ssh -F /dev/null -p 2222 -i /run/client -o BatchMode=yes \
    -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/run/known_hosts \
    -o ConnectTimeout=4 lab@"$server" check)" = 1000
ip netns exec peer busybox wget -q -T 4 -O /run/reply "http://$server:8080/"
printf 'resident-ok\n' | cmp - /run/reply
if [ "$1" = check ] && [ ! -f /run/slewed ] && grep -q '^L1 NTP slew_us=' /run/time.log; then
    echo "VM CLOCK slew"
    touch /run/slewed
fi
if [ "$1" = start ]; then
    test "$(apt-config shell P APT::Periodic::Enable)" = "P='0'"
    test "$(stat -f -c %T /run/log/journal)" = tmpfs
    test -z "$(ip route show default)"
    echo "VM CLOCK step journal=tmpfs apt=off"
    echo "VM HEALTH $(systemctl --version | head -1) ssh=1000 http=exact"
fi
