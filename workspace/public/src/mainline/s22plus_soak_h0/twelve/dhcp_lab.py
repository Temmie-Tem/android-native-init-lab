"""Exercise the packaged DHCP gates in disposable network namespaces.

The optional renewal experiment uses an observation hook outside both images.
Its client and server occupy separate private namespaces. No host interface,
router, lease files, physical device, or approval state is configured here.
"""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess

if __package__:
    from . import inspect_boards as boards, plan, wire
else:
    import inspect_boards as boards
    import plan
    import wire

require=wire.require
MEMBERS=("busybox","check_lease","lease")


def archive(name):
    fact=boards.check(name)
    file=boards.b.ROOT/name/"build/board/init.cpio.gz"
    items,_=boards.inspect.initramfs_entries(boards.b.checked(file,fact["image"]))
    files={key:e["data"] for key in MEMBERS for e in items if e["name"]=="network/"+key}
    require(len(files)==3,"missing DHCP programs")
    return files


def execute(files,script,seconds=10):
    require(set(files)==set(MEMBERS) or set(files)==set(MEMBERS+("observe",)),"unexpected lab file")
    with ExitStack() as stack:
        fds=[]
        args=["/usr/bin/unshare","--user","--map-root-user","--net","--mount","--propagation","private",
              "--pid","--fork","--kill-child","--mount-proc"]
        prefix="""set -o pipefail
test "$OLD" != "$(readlink /proc/self/ns/net)"
test "$USERNS" != "$(readlink /proc/self/ns/user)"
test "$(ip -o link | wc -l)" -eq 1
mount -t tmpfs -o size=16m,nosuid,nodev,mode=0700 tmpfs /run
mkdir /run/net
"""
        for name,data in files.items():
            fd=os.memfd_create("h0-dhcp",os.MFD_CLOEXEC)
            stack.callback(os.close,fd)
            require(os.write(fd,data)==len(data),"short archive member")
            os.lseek(fd,0,0)
            fds.append(fd)
            prefix+=f"cat <&{fd} > /run/net/{name} && chmod 0500 /run/net/{name}\n"
        result=subprocess.run(args+["/bin/bash","-euc",prefix+script],pass_fds=fds,
            cwd="/",capture_output=True,stdin=subprocess.DEVNULL,timeout=seconds,
            env={"LANG":"C","PATH":"/usr/sbin:/usr/bin","OLD":os.readlink("/proc/self/ns/net"),
                 "USERNS":os.readlink("/proc/self/ns/user")})
        require(result.returncode==0 and not result.stderr,"DHCP fixture failed")
        return result.stdout.decode().strip()


SERVER=r"""
# Caller owns the isolated client namespace. The server lives in a nested namespace.
unshare --net /bin/bash -euc '
    test "$(ip -o link | wc -l)" -eq 1
    touch /run/server-ready
    for i in {1..100}; do if ip link show lease0 &>/dev/null; then break; fi; sleep .02; done
    ip link set lo up
    ip link set lease0 up
    ethtool -K lease0 tx off >/dev/null
    ip addr add 192.168.73.1/24 dev lease0
    exec dnsmasq --conf-file=/dev/null --user=root --group=root --no-hosts --no-resolv --no-daemon \
        --port=0 --interface=lease0 --bind-interfaces --dhcp-range=192.168.73.51,192.168.73.51,255.255.255.0,"$1"s \
        --dhcp-leasefile=/run/lan.leases --pid-file=/run/dns.pid --log-facility=- --dhcp-broadcast --dhcp-authoritative --no-ping --log-dhcp
' test-server "$duration" >/run/log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..120}; do if test -f /run/server-ready; then break; fi; sleep .02; done
test -f /run/server-ready
test -e "/proc/$server/ns/net"
test "$(readlink /proc/$server/ns/net)" != "$(readlink /proc/self/ns/net)"
ip link add wlan0 type veth peer name lease0
ip link set lease0 netns "$server"
ip link set wlan0 up
for i in {1..120}; do if test -f /run/lan.leases; then break; fi; sleep .02; done
test -f /run/lan.leases || { cat /run/log; exit 2; }
kill -0 "$server"
sleep .15
"""

ONE_SHOT=r"""
/run/net/busybox udhcpc -f -n -q -t 4 -T 3 -i wlan0 -s /run/net/lease >/run/events 2>&1
test "$(grep -c DHCPACK /run/log)" -eq 1
grep -q "lease time $duration$" /run/events
test -z "$(ip -4 route show default)"
if test -f /run/net-gateway; then
    test "$(cat /run/net-gateway)" = 192.168.73.1
    test "$(ip -4 -o addr show dev wlan0 |wc -l)" -eq 1
    ip -4 -o addr show dev wlan0 |grep -q "192.168.73.51/24"
    echo accepted
else
    test -z "$(ip -4 -o addr show dev wlan0)"
    echo refused
fi
"""

RENEW=r"""
touch /run/s12-lab
/run/net/busybox udhcpc -f -n -t 3 -T 2 -i wlan0 -s /run/net/observe >/run/events 2>&1 &
client=$!
wait_sample() {
  for ((i=0; i<$2; ++i)); do
    test ! -f /run/refused || { cat /run/refused; exit 2; }
    kill -0 "$client"
    if test -f /run/sample && grep -q " $1$" /run/sample; then return 0; fi
    sleep .1
  done
  cat /run/events
  exit 3
}
wait_sample 1 75
read -r ip mask router id start expiry count </run/sample
test "$ip" = 192.168.73.51
test "$router" = 192.168.73.1
test "$((expiry-start))" = "$duration"
ip addr add 192.168.73.51/24 dev wlan0
if [ "$duration" = 7200 ]; then sleep 1.2; kill -USR1 "$client"; fi
wait_sample 2 760
read -r ip mask router id later extended count </run/sample
test "$ip" = 192.168.73.51
test "$router" = 192.168.73.1
test "$((extended-later))" = "$duration"
test "$later" -gt "$start"
test "$extended" -gt "$expiry"
test "$(ip -4 -o addr show dev wlan0 |wc -l)" -eq 1
test "$(grep -c DHCPACK /run/log)" -eq 2
test -z "$(ip -4 route show default)"
kill "$client"
wait "$client" || true
echo $((later-start)) $count
"""

REJECT=r"""
touch /run/s12-lab
export interface=wlan0 ip=192.168.73.51 subnet=255.255.255.0 router=192.168.73.1 serverid=192.168.73.1 lease=7200
for why in server changed rebound deconfig duration stale; do
    rm -f /run/refused /run/sample
    /run/net/observe bound
    cp /run/sample /run/original
    case "$why" in
        server) serverid=192.168.73.3 /run/net/observe renew && exit 1 ;;
        changed) ip=192.168.73.52 /run/net/observe renew && exit 1 ;;
        rebound) /run/net/observe bound && exit 1 ;;
        deconfig) /run/net/observe deconfig && exit 1 ;;
        duration) lease=119 /run/net/observe renew && exit 1 ;;
        stale)
            read -r addr mask gateway dhcp began until generation </run/sample
            echo "$addr $mask $gateway $dhcp $((began-1)) $((began+30)) $generation" >/run/sample
            cp /run/sample /run/original
            /run/net/observe renew && exit 1 ;;
    esac
    test "$(cat /run/refused)" = "$why"
    /run/net/observe renew && exit 1
    cmp /run/original /run/sample
    echo "$why"
done
"""


def trial():
    rows=[]
    for name,threshold in (("pilot",825),("envelope1",plan.LAST_RESET)):
        files=archive(name)
        events=[]
        for duration in (threshold-1,threshold,7200,86400):
            answer=execute(files,f"duration={duration}\n"+SERVER+ONE_SHOT,20)
            require(answer==("accepted" if duration>=threshold else "refused"),"lease boundary")
            events.append(dict(seconds=duration,configured=answer=="accepted"))
        rows.append(dict(name=name,ap=boards.EXPECTED[name],threshold=threshold,events=events))
    # A separate trial hook. Never replace the one-shot gate in an archive.
    hook=(Path(__file__).resolve().parent/"dhcp_trial.sh").read_bytes()
    lab=dict(files,observe=hook)
    failures=execute(lab,REJECT).splitlines()
    require(failures==["server","changed","rebound","deconfig","duration","stale"],"negative case")
    renew=[]
    for duration in (7200,120):
        elapsed,generation=map(int,execute(lab,f"duration={duration}\n"+SERVER+RENEW,95).split())
        require(generation==2 and (1<=elapsed<30 if duration==7200 else 55<=elapsed<=75),
                "renewal interval")
        renew.append(dict(seconds=duration,elapsed=elapsed,trigger="signal" if duration==7200 else "automatic"))
    return dict(physical=False,authority=False,device_actions=0,external_lan=False,
                packages=rows,prototype=dict(in_images=False,hook=hashlib.sha256(hook).hexdigest(),
                                            observed=renew,refusals=failures))


if __name__=="__main__":
    print(json.dumps(trial(),indent=2))
