"""Deterministic shell tests, with no actual interfaces, sleep or host /run."""
from pathlib import Path
import subprocess as sp
import tempfile

script=(Path(__file__).resolve().parents[1]/'outage').read_text()
script=script.replace('/run/','./').replace('/proc/uptime','uptime').replace('/sys/class/net/wlan0/flags','flags')
script=script.replace('ct-ip ','net_model ')
assert 'ct-ip' not in script
for case in ('healthy','early','stale','late','down_failed','route_failed','changed','dns_changed','lost','no_usb'):
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        model="""set -eu
echo 'address mask gateway server 1 3600 1' >lease.active
echo resolver >ct-resolver
echo '10.00 0' >uptime
echo 0 >flags
case "$1" in
  stale) touch lease.stop ;;
  late) echo '380.00 0' >uptime ;;
  early) echo 1 >flags ;;
esac
mode=$1
sleep() { :; }
net_model() {
    echo "$*" >>calls
    if [ "$1" = route ]; then
        test "$mode" != route_failed
    elif [ "$5" = down ]; then
        test "$mode" != down_failed
    else
        test "$5" = up
        if [ "$mode" != no_usb ]; then echo 0 >ct2-usb; fi
        if [ "$mode" != lost ]; then echo 'address mask gateway server 31 3600 2' >lease.active; fi
        if [ "$mode" = changed ]; then echo 'new mask gateway server 31 3600 2' >lease.active; fi
        if [ "$mode" = dns_changed ]; then echo changed >ct-resolver; fi
    fi
}
set +e
"""
        p=sp.run(['/bin/sh','-c',model+script,'test',case],cwd=root,timeout=3)
        status=(root/'ct1.result').read_text()
        calls=(root/'calls').read_text() if (root/'calls').exists() else ''
        assert not (root/'ct3-down').exists()
        if case in ('stale','late'):
            assert 'FAIL outage' in status and not calls and p.returncode
        elif case=='down_failed':
            assert 'FAIL wlan_down' in status and p.returncode
        else:
            assert calls.count('wlan0 down')==calls.count('wlan0 up')==1
            if case=='healthy':
                assert 'PASS renew' in status and 'PASS route' in status and 'FAIL' not in status
            else:
                why={'early':'down','lost':'renew','no_usb':'usb'}.get(case,'route')
                assert 'FAIL '+why+' value=' in status,case
                if case in ('changed','dns_changed'):
                    assert 'route replace' not in calls
        print(case,'passed')
