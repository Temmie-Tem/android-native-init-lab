"""Select only the portable CT4 sources. No y2q boot input or credentials."""
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
SHARED=HERE.parents[2]/'mainline/s20plus_y2q_h0/ct4/shared'


def clock_files():
    return {'nettime.py':(SHARED/'nettime.py').read_bytes(),
            'clock_boot.py':(HERE/'clock_boot.py').read_bytes(),
            'banner.py':(SHARED/'banner.py').read_bytes()}


def service(ram,add,replace,only,router):
    sys.path.insert(0,str(SHARED))
    from apply import bounded
    def put(name,data,mode=0o100444):
        key='debian/'+name
        data=data.encode() if isinstance(data,str) else data
        if key in ram:replace(ram,key,data)
        else:add(ram,key,data,mode)
    def text(name):return ram['debian/'+name][0].decode()
    units='etc/systemd/system/'
    for name,data in clock_files().items():put(name,data)
    # The RAM donor uses only /etc/hosts. CT4 resolves peer names via
    # the station router. Keep existing local lookups first for localhost.
    nss='etc/nsswitch.conf'
    put(nss,only(text(nss),'hosts: files\n','hosts: files dns\n'))
    put('etc/resolv.conf',f'nameserver {router}\noptions timeout:2 attempts:1\n')
    put('etc/systemd/journald.conf',(SHARED/'journald.conf').read_bytes())
    put('opt/honeydispatch/retention.py',(SHARED/'retention.py').read_bytes())
    files=['opt/honeydispatch/honeypot/app.py','opt/honeydispatch/honeypot/log_store.py',units+'honey-app.service']
    for name,result in zip(files,bounded(*(text(f) for f in files)),strict=True):
        put(name,result)
    assert 'size=8m,' in text('honey-mount.sh')
    # Remove both ends of the historical clock command and drop its capability.
    admin=text('server1_admin.py')
    a=admin.index("    elif request == ['utc']")
    b=admin.index("    else:\n        raise ValueError('unsupported operation')",a)
    admin=admin[:a]+admin[b:]
    admin=admin[:admin.index("            if words == ['utc']")]+admin[admin.index("            header = stream.read(8)"):]
    compile(admin,'server1_admin.py','exec')
    put('server1_admin.py',admin)
    put(units+'server1-admin@.service',only(text(units+'server1-admin@.service'),'CapabilityBoundingSet=CAP_SYS_TIME','CapabilityBoundingSet='))
    put(units+'s7-clock.service',f'''[Unit]
DefaultDependencies=no
After=resident-keys.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -IB /clock_boot.py {int(time.time())}
ExecStartPost=/usr/bin/systemctl --no-block start honey-app.service honey-proxy.service
NoNewPrivileges=yes
CapabilityBoundingSet=CAP_SYS_TIME
RestrictAddressFamilies=AF_UNIX AF_INET AF_NETLINK
StandardOutput=journal
StandardError=journal
TimeoutStartSec=16s
TimeoutStopSec=2s
AllowedCPUs=1
TasksMax=12
MemoryMax=64M
''')
    put(units+'resident.target',text(units+'resident.target')+'Wants=s7-clock.service\n')
    put('etc/profile',text('etc/profile')+'''
if test -t 0 && test -t 1 && test -d /slot/A; then
    echo "Verified A snapshot in RAM, read only. Use /slot/A to inspect it."
    cd /slot/A
fi
''')
