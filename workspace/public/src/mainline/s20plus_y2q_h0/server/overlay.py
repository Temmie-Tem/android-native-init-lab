"""Selective server5 Debian overlay for the y2q RAM root."""
import hmac
import ipaddress
from pathlib import Path
import re
import secrets
import subprocess as sp

import ramdisk as r


def read(raw):
    """Iterate newc without copying the entire suffix on every entry."""
    data = memoryview(raw)
    while data[:6]==b'070701':
        h=[int(bytes(data[n:n+8]),16) for n in range(6,110,8)]
        name=bytes(data[110:109+h[11]]).decode().removeprefix('./')
        start=(110+h[11]+3)&~3
        if name=='TRAILER!!!':return
        assert '..' not in Path(name).parts and not name.startswith('/')
        yield name,(bytes(data[start:start+h[6]]),h[1],h[2],h[3],h[10])
        data=data[(start+h[6]+3)&~3:]
    raise ValueError('bad newc')


HERE = Path(__file__).resolve().parent
PORT = HERE/'port'
UNITS = 'etc/systemd/system/'
DONOR = '82b13c5fa128722695591767b4ec7379722a186db0c24816e12c335676c3dfd8'


def overlay(donor, seconds):
    """Only common Debian files from the pinned private server5 build."""
    assert r.sha(donor)==DONOR
    rows = dict(read(sp.check_output(['zstd','-dc',r.d/'base.zst'])))
    def put(name,data,mode=0o644):
        rows[name]=(data if isinstance(data,bytes) else data.encode(),0o100000|mode,0,0,0)
    def edit(name,old,new):
        s=rows[name][0].decode()
        assert s.count(old)==1, name
        put(name,s.replace(old,new),rows[name][1]&0o777)
    def directory(name,uid=0):
        rows[name]=(b'',0o40700 if uid else 0o40755,uid,uid,0)
    for path,row in read(sp.check_output(['zstd','-dc',donor])):
        if not path.startswith('debian/'):
            continue
        name=path[7:]
        if name.startswith(('usr/bin/','usr/lib/','usr/share/')) and name not in (
                'usr/bin/labctl','usr/bin/s22-health','usr/bin/tree'):
            assert row[1]>>12 in (4,8,10) and not row[1]&0o6000
            rows.setdefault(name,row)
        elif name in (UNITS+'server5-keys.socket', UNITS+'server5-keys@.service','etc/profile'):
            rows[name]=row
    for name in list(rows):
        for parent in Path(name).parents:
            if str(parent) not in rows:
                directory(str(parent))
    edit('etc/profile','lab@s22','\\u@s20')
    edit('etc/profile','/usr/bin/s22-health','/usr/bin/s20-health')
    edit('etc/passwd','/home/lab:/bin/sh','/home/lab:/bin/bash\noperator:*:1001:1001::/home/operator:/bin/bash')
    edit('etc/group','lab:x:1000:', 'lab:x:1000:\noperator:x:1001:')
    directory('home/lab/work',1000)
    directory('home/operator',1001)
    directory('home/operator/work',1001)
    put('usr/bin/tree',(PORT/'server5_tree.py').read_bytes(),0o755)
    put('usr/bin/labctl',(HERE/'labctl').read_bytes(),0o755)
    for name in ['s20-health','s22-health']:
        put('usr/bin/'+name,'#!/bin/sh\nexec /usr/bin/python3 -IB /server5_history.py "$@"\n',0o755)
    for name in ['server5_history.py','server5_keys.py']:
        put(name,(PORT/name).read_bytes())
    put('health.py',(HERE/'health.py').read_bytes())
    put('server5-health','')
    put('duration',f'{seconds}\n')
    put(UNITS+'health.service','''[Unit]
DefaultDependencies=no
After=resident-keys.service
[Service]
ExecStart=/usr/bin/python3 -IB /health.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
MemoryMax=64M
TasksMax=4
''')
    edit(UNITS+'resident.target','Wants=resident-station.service',
         'Wants=resident-station.service health.service server5-keys.socket')
    edit(UNITS+'resident-station.service','Type=oneshot\nRemainAfterExit=yes','Type=simple')
    edit('usr/bin/panel','read|hold|off|confirm-dark|sense|admit|idle) ',
         'read|hold|off|confirm-dark|still-lit|sense|admit|idle) ')
    edit('usr/bin/panel','usage: panel read|hold|off|status|confirm-dark|sense',
         'usage: panel read|hold|off|status|confirm-dark|still-lit|sense')
    peer={k:ipaddress.IPv4Address(int(v)) for k,v in re.findall(r'#define (\w+) (\d+)U',(r.c/'peers.h').read_text())}
    net=ipaddress.IPv4Network((peer['WIFI_PC'],24),strict=False)
    assert net.is_private and peer['USB_PC'] not in net
    put('etc/lan-pc',str(peer['WIFI_PC'])+'\n',0o600)
    put('usr/bin/lease',(HERE/'dhcp-hook').read_text().replace('NETMASK',str(net.netmask)),0o700)
    put('repair.sh',(PORT/'server5_repair.sh').read_bytes(),0o600)
    stage=rows['usr/bin/stage'][0].decode()
    put('usr/bin/stage',stage[:stage.index('    udhcpc')]+(HERE/'join.sh').read_text()+'    ;;\n*) exit 99 ;;\nesac\n',0o700)
    # Preserve the private PC credential. Only it can access the panel,
    # heartbeat and key broker. Other home clients have a distinct uid.
    edit('etc/ssh/sshd_config','AuthorizedKeysFile /etc/ssh/lab.pub\nAllowUsers lab',
         'AuthorizedKeysFile none\nAllowUsers lab operator')
    put('etc/ssh/sshd_config',rows['etc/ssh/sshd_config'][0].decode()+f'''
SetEnv LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=Asia/Seoul PATH=/usr/bin:/usr/sbin:/bin:/sbin
MaxAuthTries 3
MaxSessions 1
LoginGraceTime 12
MaxStartups 6
PerSourcePenalties no
Match User lab Address {peer["USB_PC"]},{peer["WIFI_PC"]}
    AuthorizedKeysFile /etc/ssh/lab.pub
Match User operator Address {net}
    AuthorizedKeysFile /etc/ssh/operators
''')
    secret=r.keys/'enrollment'
    if not secret.exists():
        with secret.open('xb') as out:
            out.write(secrets.token_bytes(32))
    put('etc/ssh/operators','')
    put('etc/ssh/enroll',hmac.digest(secret.read_bytes(),b'S5 operator list v1\0','sha256'),0o400)
    for name in ['server5_pc.py','server5_history.py','server5_keys.py']:
        (r.d/name).write_bytes((PORT/name).read_bytes())
    (r.d/'s20').write_text('#!/bin/sh\nexec python3 -B "$(dirname "$0")/server5_pc.py" "$@"\n')
    (r.d/'s20').chmod(0o700)
    (r.d/'duration').write_text(f'{seconds}\n')
    for name in ['usr/bin/stage','usr/bin/lease','repair.sh','usr/bin/panel','etc/profile']:
        sp.run(['bash','-n'],input=rows[name][0],check=True)
    raw=r.archive(rows)
    assert dict(read(raw))==rows
    print('ramdisk files',len(rows),'bytes',len(raw))
    packed=sp.check_output(['zstd','-q','-T1','-19','--check',f'--stream-size={len(raw)}','-c'],input=raw)
    assert sp.check_output(['zstd','-dc'],input=packed)==raw
    (r.c/'initrd.gz').write_bytes(packed)
    print('packed',len(packed),r.sha(r.c/'initrd.gz'))
