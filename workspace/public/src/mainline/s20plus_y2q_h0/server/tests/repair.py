"""Run server5's repair loop with a simulated carrier and time. No interfaces."""
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

script=(Path(__file__).resolve().parents[1]/'port/server5_repair.sh').read_text()
with TemporaryDirectory() as tmp:
    base=Path(tmp)
    (base/'lease.active').write_text('addr mask gw server 0 120 1\n')
    script=script.replace('/run/',tmp+'/').replace('/proc/uptime',tmp+'/time')
    script=script.replace('/bin/iw','iw_mock').replace('/bin/wpa_cli','wpa_mock')
    script=script.replace('b=/bin/busybox','b=mock').replace('>/dev/null 2>&1','')
    stub='''
ticks=0
dhcp=$$
echo "0 0" >time
matched() { [ "$ticks" -lt 1 ] || [ "$ticks" -ge 9 ]; }
iw_mock() { echo linked; }
wpa_mock() { echo "$ticks:$*" >>commands; }
mock() {
    case "$1" in
        sleep)
            ticks=$((ticks+1))
            echo "$((5*ticks)) 0" >time
            [ "$ticks" -lt 26 ] || exit 0 ;;
        ip) echo "$ticks:$*" >>commands ;;
        rm|mv) command "$@" ;;
        *) exit 13 ;;
    esac
}
'''
    sp.run(['/bin/sh','-s'],input=stub+script,text=True,cwd=base,check=True,timeout=4)
    lines=(base/'commands').read_text().splitlines()
    assert [int(line.split(':')[0]) for line in lines if line.endswith('reassociate')]==[1,7]
    assert (base/'reconnects').read_text().strip()=='1' and not (base/'repairing').exists()
    assert '24:ip addr flush dev wlan0' in lines and (base/'lease.stop').exists()
    print('40 second outage, one reassociation per 30 s, reconnect recorded, expired lease flushed')
