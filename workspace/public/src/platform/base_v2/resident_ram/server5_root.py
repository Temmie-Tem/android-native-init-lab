"""Private archive overlays. No new path to the station protocol or web services."""
import hmac
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import re

from server1 import HERE, U, only, require
from server5_keys import TAG


def network(ram,out,case):
    model=case!='board'
    lan=re.search(r'APT_HOST_IP "([^"]+)"',(out/'peer_constants.h').read_text())[1]
    usb=re.search(r'canary_device_ip\[\]="([^"]+)"',(out/'board.inc').read_text())[1]
    net=IPv4Network((lan,24),strict=False)
    require(net.is_private and IPv4Address(usb) not in net,'unexpected subnet')
    # The sole supported home LAN is the bound PC's connected /24. Require
    # an exact ACK for this prefix before assigning a WLAN address. A lease
    # for any other prefix cannot enable the listener.
    rules,*meta=ram['l1.nft']
    rules=rules.decode()
    pc,=[s for s in rules.splitlines() if 'wlan0' in s and '18080' in s]
    require('ip saddr '+lan+' ' in pc,'PC policy changed')
    match=f'        iifname "wlan0" ip saddr {net} ip daddr {net} tcp dport 2222'
    rules=only(rules,pc,pc+'\n'+match+' ct state established counter accept\n'+
               match+' ct state new limit rate 12/minute burst 4 packets counter accept')
    rules=only(rules,'        meta skuid { 981, 982 } counter drop',
               f'        oifname "wlan0" ip saddr {net} ip daddr {net} tcp sport 2222 ct direction reply ct state established accept\n'
               '        meta skuid { 981, 982 } counter drop')
    if case in ('home','floor'):
        # SLIRP maps every hostfwd to the gateway. Move only the SSH PC
        # exemption to another model peer. No other port changes.
        rules=only(rules,pc,pc.replace('2222, ',''))
        lan=str(net[17])
        if case=='floor':
            # Keep the VM peer outside the permitted source prefix on
            # port 2222 only. Even a valid PC still gets HTTP on WLAN.
            other=next(block for block in net.subnets() if IPv4Address(lan) not in block)
            rules=rules.replace(match,match.replace(f'saddr {net}',f'saddr {other}'))
    ram['l1.nft']=(rules.encode(),*meta)
    lease,*meta=ram['network/lease']
    lease=only(lease.decode(),'fail() { : >/run/lease.stop; exit 1; }','''fail() {
    : >/run/lease.stop
    "$b" ip addr flush dev wlan0 || "$b" ifconfig wlan0 down || :
    exit 1
}''')
    lease=only(lease,'deconfig) [ ! -e /run/lease.active ] || fail; exit 0 ;;',
               '''deconfig)
        if [ -e /run/lease.active ]; then
            : >/run/lease.stop
            "$b" ip addr flush dev wlan0 || fail
        fi
        exit 0 ;;''')
    lease=only(lease,'bound) [ ! -e /run/lease.active ] || fail; event o ;;',
               'bound) if [ -e /run/lease.active ]; then set -- renew; else event o; fi ;;')
    lease=only(lease,'read -r up rest </proc/uptime',f'''[ "$subnet" = "{net.netmask}" ] || fail
case "$ip" in {str(net.network_address).rsplit('.',1)[0]}.*) ;; *) fail ;; esac
read -r up rest </proc/uptime''')
    lease=only(lease,'    event i','''    printf 'ListenStream=%s:2222\\n' "$ip" >>/debian/etc/systemd/system/home-ssh.socket
    event i''')
    lease=only(lease,'''[ "$now" -lt "$((began+ttl))" ] && /init --check-lease "$ip" || fail''',
               '''{ /init --check-lease "$ip" || {
            "$b" ifconfig wlan0 "$ip" netmask "$subnet" up && /init --check-lease "$ip"
        }; } || fail''')
    lease=only(lease,'if [ "$1" = bound ]; then printf', '"$b" rm -f /run/lease.stop\nif [ "$1" = bound ]; then printf')
    ram['network/lease']=(lease.encode(),*meta)
    script,*meta=ram['network/station']
    script=script.decode().split('\n(\n    while true; do')[0]
    require('dhcp=$!' in script and 'event h' in script and 'iw.next' not in script,'station hook')
    repair=(HERE/'server5_repair.sh').read_text()
    if model:
        repair=repair.replace('/run/net/virtio-model','/vm-iw')
        script=only(script,'( /network/busybox sleep 90 && kill -USR1 "$dhcp" ) </dev/null 7>&- &','')
    script+='\n'+repair
    if case in ('short','home'):
        # t=60 s station promotion plus a complete observation interval.
        script+='''(
    b=/run/net/busybox
    "$b" sleep 125
    interface=wlan0 /run/net/lease deconfig
    read -r addr mask rest </run/lease.active
    if /init --check-lease "$addr"; then exit 1; fi
    "$b" ip link set wlan0 down
    "$b" sleep 76
    "$b" ip link set wlan0 up
) </dev/null >/dev/null 2>&1 7>&- &
'''
    ram['network/station']=(script.encode(),*meta)
    return lan,usb


def overlay(ram,out,work,host,operators,case):
    lan,usb=network(ram,out,case)
    ram['nft_limit.ko']=((work/'kbuild/nft_limit.ko').read_bytes(),0o100400,0,0,0)

    def put(name,data,mode=0o100644,uid=0):
        parent=name.rpartition('/')[0]
        if parent and 'debian/'+parent not in ram:
            put(parent,b'',0o40755)
        ram['debian/'+name]=(data.encode() if isinstance(data,str) else data,mode,uid,uid,0)

    def get(name):
        return ram['debian/'+name][0].decode()

    for file in sorted((work/'tools').rglob('*')):
        if file.is_file():
            path=str(file.relative_to(work/'tools'))
            data=file.read_bytes()
            if path.startswith('usr/lib/aarch64-linux-gnu/') and 'debian/'+path in ram:
                require(data==ram['debian/'+path][0],'conflicting shared library')
                continue
            put(path,data,0o100755 if data.startswith(b'\x7fELF') else 0o100644)
    from root import needed, LIB
    for path in ('usr/bin/nano','usr/bin/htop',LIB+'/libncursesw.so.6'):
        for lib in needed(work/'tools'/path):
            require('debian/'+LIB+'/'+lib in ram,'missing ELF dependency '+lib)
    put('etc/localtime','../usr/share/zoneinfo/Asia/Seoul',0o120777)
    put('etc/timezone','Asia/Seoul\n')
    put('etc/passwd',only(get('etc/passwd'),'/home/lab:/bin/sh','/home/lab:/bin/bash'))
    put('home/lab',b'',0o40755)
    put('home/lab/work',b'',0o40700,1000)
    put('etc/profile','''export LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=Asia/Seoul
export PATH=/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin
unset HISTFILE
export XDG_CONFIG_HOME="$HOME/work/.config" XDG_CACHE_HOME="$HOME/work/.cache"
export XDG_DATA_HOME="$HOME/work/.local/share"
case $- in
    *i*) PS1='\\[\\e[1;36m\\]lab@s22\\[\\e[0m\\] \\w \\$ '
         cd "$HOME/work"
         . /usr/share/bash-completion/bash_completion
         /usr/bin/s22-health welcome ;;
esac
''')
    for name in 'vi more basename dirname env mktemp realpath stat stty tty reset mv cp rm rmdir chmod du find sort uniq tr xargs which true clear less'.split():
        if 'debian/usr/bin/'+name not in ram:
            put('usr/bin/'+name,'busybox',0o120777)
    put('usr/bin/top','busybox',0o120777)
    put('usr/bin/tree', (HERE/'server5_tree.py').read_bytes(),0o100755)
    put('usr/bin/s22-health','#!/bin/sh\nexec /usr/bin/python3 -IB /server5_history.py "$@"\n',0o100755)
    for name in ('server5_history.py','server5_keys.py'):
        put(name,(HERE/name).read_bytes())
    put('etc/ssh/host',host.read_bytes(),0o100600)
    put('etc/ssh/host.pub',host.with_suffix('.pub').read_bytes())
    put('etc/ssh/operators',operators)
    put('etc/ssh/enroll',hmac.digest(ram['wifi.key'][0],TAG,'sha256'),0o100400)
    keys=get('keys.sh')
    gen,=[line for line in keys.splitlines() if 'ram-host' in line]
    put('keys.sh',only(keys,gen,'cp /etc/ssh/host.pub /run/host.pub'))
    conf=only(get('etc/ssh/sshd_config'),'HostKey /run/host','HostKey /etc/ssh/host')
    conf=only(conf,'SetEnv PATH=', 'SetEnv LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=Asia/Seoul PATH=')
    conf+='MaxSessions 1\nLoginGraceTime 12\nMaxAuthTries 3\nMaxStartups 6\nPerSourcePenalties no\n'
    local=str(IPv4Address(2**31-2**24+1))
    put('etc/ssh/sshd_config',conf+f'ListenAddress {usb}\nListenAddress {local}\n')
    home=only(conf,'AuthorizedKeysFile /etc/ssh/lab.pub /run/self.pub','AuthorizedKeysFile /etc/ssh/operators')
    put('etc/ssh/home.conf',home+f'Match Address {lan}\n    AuthorizedKeysFile /etc/ssh/lab.pub /etc/ssh/operators\n')
    if case=='floor':
        put('keys.sh',get('keys.sh')+'''/usr/sbin/sshd -T -f /etc/ssh/home.conf |
    grep -E '^(passwordauthentication|authenticationmethods|permitrootlogin|kbdinteractiveauthentication|disableforwarding|maxsessions|allowusers|authorizedkeysfile) ' >/run/home-test
''')
    put(U+'home-ssh.socket','''[Unit]
DefaultDependencies=no
Requires=resident-keys.service
After=resident-keys.service
[Socket]
Accept=yes
MaxConnections=4
MaxConnectionsPerSource=2
TriggerLimitIntervalSec=0
''')
    put(U+'home-ssh@.service','''[Unit]
DefaultDependencies=no
[Service]
ExecStart=/usr/sbin/sshd -i -e -f /etc/ssh/home.conf
StandardInput=socket
StandardOutput=socket
StandardError=journal
TasksMax=18
MemoryMax=80M
AllowedCPUs=2
LimitNOFILE=128
''')
    put(U+'server5-keys.socket','''[Unit]
DefaultDependencies=no
[Socket]
ListenStream=/run/server5-keys.sock
Accept=yes
MaxConnections=2
SocketUser=lab
SocketMode=0600
''')
    put(U+'server5-keys@.service','''[Unit]
DefaultDependencies=no
[Service]
ExecStart=/usr/bin/python3 -IB /server5_keys.py serve
StandardInput=socket
StandardOutput=socket
StandardError=journal
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_UNIX
RuntimeMaxSec=15
AllowedCPUs=1
MemoryMax=48M
TasksMax=3
UMask=0077
''')
    put(U+'resident.target',get(U+'resident.target')+'Wants=home-ssh.socket server5-keys.socket\n')
    put('etc/systemd/journald.conf',get('etc/systemd/journald.conf').replace('16M','96M').replace('2M','8M')+'RuntimeMaxFiles=16\n')
    admin=get('server1_admin.py')
    admin=only(admin,"            member = tarfile.TarInfo('journal.txt')",
               """            ring = Path('/server5-health').read_bytes().replace(b'\\0',b'')
            member=tarfile.TarInfo('minutes.txt')
            member.size, member.mtime=len(ring),int(time.time())
            tar.addfile(member,io.BytesIO(ring))
            member = tarfile.TarInfo('journal.txt')""")
    # Keep a single journal copy in RAM while sending the archive over SSH.
    admin=only(admin,'import tarfile','import tarfile\nimport tempfile')
    start=admin.index('        journal = subprocess.check_output(')
    end=admin.index('            ring =',start)
    admin=admin[:start]+"""        with tempfile.TemporaryFile(dir='/tmp') as journal:
            subprocess.run(['journalctl','--utc','--no-pager','-o','short-iso-precise'],
                           check=True,stdout=journal,timeout=30)
            size=journal.tell()
            journal.seek(0)
            buf = io.BytesIO(data)
            with tarfile.open(fileobj=buf, mode='a') as tar:
"""+admin[end:]
    start=admin.index('            ring =')
    end=admin.index('        data = buf.getvalue()',start)
    body=admin[start:end].replace('len(journal)','size').replace('io.BytesIO(journal)','journal')
    admin=admin[:start]+''.join('    '+line for line in body.splitlines(True))+admin[end:]
    compile(admin,'server1_admin.py','exec')
    put('server1_admin.py',admin)
