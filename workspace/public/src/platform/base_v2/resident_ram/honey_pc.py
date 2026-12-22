"""Bounded PC check during an existing, authenticated HoneyDispatch service."""
from http.client import HTTPConnection
from ipaddress import IPv4Address, IPv4Interface
from pathlib import Path
import subprocess
import sys
import tempfile

# Run as lab. Require synchronous local refusal, never a timeout or a remote
# refusal. TEST-NET-2 represents an off-LAN destination without a real server.
CHECK = b'''
import errno, fcntl, ipaddress, os, socket
from pathlib import Path
if os.getuid() != 1000 or os.access('/var/lib/hdlogs/data/logs', os.R_OK):
    raise RuntimeError('wrong account or log access')
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    addr = fcntl.ioctl(s, 0x8915, b'wlan0'.ljust(256, b'\\0'))[20:24]
    net = ipaddress.IPv4Network((addr, 24), strict=False)
    outside = ipaddress.IPv4Address(bytes((198, 51, 100, 9)))
    results = []
    for peer in (net[253], net[254], outside):
        if peer.packed == addr or outside in net:
            raise RuntimeError('ambiguous probe address')
        try:
            s.sendto(b'', (str(peer), 9))
        except OSError as e:
            if e.errno == errno.EPERM or (peer == outside and e.errno == errno.ENETUNREACH):
                results.append(errno.errorcode[e.errno])
                continue
            raise
        raise RuntimeError('unexpected outbound send')
print(Path('/run/hdapp/recorded').read_text().strip(), *results)
'''


def trial(host, http, ssh, honey, client, known, boot, key, *, source=None):
    from exercise import host_key
    from s22plus_native_records_v3 import require

    def get(port, path):
        conn = HTTPConnection(host, port, timeout=6, source_address=(source,0) if source else None)
        try:
            conn.request('GET', path, headers={'User-Agent':'RAM-synthetic'})
            response = conn.getresponse()
            require(response.status == 200, f'HTTP {response.status}')
            return response.read(65536)
        finally:
            conn.close()

    public = host_key(get(http, '/host'), boot, key)
    if not known.exists():
        known.write_bytes(b'ram '+public)
    require(known.read_bytes() == b'ram '+public, 'host changed')
    cmd = ['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none',
           '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={known}',
           '-i',client,'-p',str(ssh)]
    if source:
        cmd.extend(['-b',source])
    cmd.append('lab@'+host)
    before = subprocess.check_output(cmd+['cat /run/hdapp/recorded'], timeout=8)
    for i in range(2):
        get(honey, f'/?ram_test={i}')
    total, *errors = subprocess.check_output(cmd+['python3 -IB -'], input=CHECK, timeout=10).split()
    require(int(total) == int(before)+2 and errors[:2] == [b'EPERM']*2 and len(errors) == 3
            and errors[-1] in (b'EPERM',b'ENETUNREACH'), 'unverified log count or egress')
    print('recorded', int(before), '->', int(total), 'LAN/LAN/off-LAN', *(e.decode() for e in errors), flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: honey_pc.py STATION_FIELDS_JSON SIGNED_STATION_DIRECTORY')
    from ram_build import WORK, read, require
    from exercise import station
    from s22plus_native_records_v3 import verify
    from honey_ram import STUDY

    fields, trace = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    delivery = read(verify(read(fields)['station']))
    require(delivery['study'] == STUDY, 'wrong trial')
    report = station.decode(trace, delivery, read(trace/'consumed.json')['owner'])
    require(report['send_accepted'] and len(report['events']) == 27, 'incomplete station')
    wlan = IPv4Interface(delivery['lan_plan']['host'])
    peer = IPv4Address(read(verify(report['packet_received']))['source'])
    require(peer in wlan.network and peer != wlan.ip, 'wrong LAN')
    usb = delivery['network']
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        for link, host, source in [('usb',usb['device_ip'],usb['host_ip']), ('wifi',str(peer),str(wlan.ip))]:
            print(link, end=' ')
            trial(host,8081,2222,18080,WORK/'board-client',Path(tmp)/'known_hosts',
                  report['boot'],verify(delivery['wifi_key']).read_bytes(),source=source)
