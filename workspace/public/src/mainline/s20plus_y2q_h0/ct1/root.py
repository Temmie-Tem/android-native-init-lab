"""One BOOT archive. Make the second tree by allow-listed copies into charged tmpfs."""
import hashlib
import ipaddress as ip
import json
import re
import secrets
import subprocess as sp
import sys
from pathlib import Path

from ct1 import base, b, c, here, inputs, p, r, server
from overlay import read
sys.path.insert(0,str(server/'port'))
from server5_keys import parse

assert not (p/'packaged').exists()
if not (p/'base.zst').exists():
    b.run(sys.executable,'-B',base/'ramdisk.py',p)
    (c/'initrd.gz').rename(p/'base.zst')
rows=dict(read(sp.check_output(['zstd','-dc',p/'base.zst'])))
def put(name,data=b'',mode=0o644,uid=0):
    if isinstance(data,str):
        data=data.encode()
    rows[name]=(data,0o100000|mode,uid,uid,0)

def link(name,target):
    rows[name]=(target.encode(),0o120777,0,0,0)

def directory(name):
    rows.setdefault(name,(b'',0o40755,0,0,0))

def edit(name,old,new):
    raw=rows[name][0].decode()
    assert raw.count(old)==1,name
    put(name,raw.replace(old,new),rows[name][1]&0o777)

def inner(name,*args):
    put('seed/'+name,*args)

def text(name):
    return rows[name][0].decode()

def key(name):
    path=p/'keys'/name
    if not path.exists():
        b.run('ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',path)
    return path

secret=key('ct-host')
client=key('ct-operator')
public=parse(client.with_suffix('.pub').read_bytes()+Path(sys.argv[2]).read_bytes())
(p/'keys/ct-known').write_bytes(b'ct1 '+secret.with_suffix('.pub').read_bytes())
peer={k:ip.IPv4Address(int(v)) for k,v in re.findall(r'#define (\w+) (\d+)U',(c/'peers.h').read_text())}
lan=ip.IPv4Network((peer['WIFI_PC'],24),strict=False)
assert lan.is_private and peer['USB_PC'] not in lan
netfile=p/'subnet'
if not netfile.exists():
    while True:
        net=ip.IPv4Network(((172<<24)+(16<<16)+secrets.randbelow(1<<18)*4,30))
        if not net.overlaps(lan):
            netfile.write_text(str(net))
            break
net=ip.IPv4Network(netfile.read_text())
assert net.is_private and not net.overlaps(lan)
put('etc/ct-net',f"inside={net[2]}\noutside={net[1]}\nlan={lan}\npeer={peer['WIFI_PC']}\n",0o644)
put('etc/lan-pc',str(peer['WIFI_PC'])+'\n',0o600)
put('usr/bin/lease',(server/'dhcp-hook').read_text().replace('NETMASK',str(lan.netmask)),0o700)
edit('usr/bin/lease',"printf '%s %s %s %s %s %s %s", (here/'resolver').read_text()+"printf '%s %s %s %s %s %s %s")
stage=text('usr/bin/stage')
put('usr/bin/stage',stage[:stage.index('    udhcpc')]+(server/'join.sh').read_text()+'    ;;\n*) exit 99 ;;\nesac\n',0o700)
put('repair.sh',(server/'port/server5_repair.sh').read_bytes(),0o600)
units='etc/systemd/system/'
edit(units+'resident-station.service','Type=oneshot\nRemainAfterExit=yes','Type=simple')
edit(units+'resident.target','Wants=resident-station.service','Wants=resident-station.service ct1.service')
put(units+'ct1.service',(here/'ct1.service').read_bytes())
# Keep the outside bootstrap PC-only. Retain the 552 s fallback by
# leaving the original board DT without a server extension cell.
edit('etc/ssh/sshd_config','AllowUsers lab',f"AllowUsers lab@{peer['WIFI_PC']} lab@{peer['USB_PC']}")
for f in ('supervise','net','ct1-read'):
    put('usr/bin/'+f,(here/f).read_bytes(),0o700 if f=='supervise' else 0o755)
special=[(0,8),(10,8),(100*256+64,10),(127,8),(169*256+254,16),(172*256+16,12),(192*256+168,16),(198*256+18,15),(224,3)]
ranges=', '.join(str(ip.IPv4Network((n<<(24 if bits<=8 else 16),bits),strict=False)) for n,bits in special)
edit('usr/bin/net','PRIVATE_NETS',ranges)
for app in 'cat tr head tail mkdir cp chmod chown ln du rm awk sed cut wc grep mount sleep ip sort timeout mv stat kill udhcpc readlink date'.split():
    rows.setdefault('usr/bin/'+app,(b'busybox',0o120777,0,0,0))
for name in ('keeper','probe'):
    b.run('aarch64-linux-gnu-gcc','-Os','-s','-Wall','-Wextra','-Werror',here/(name+'.c'),'-o',p/name)
    b.run('file',p/name)
put('keeper',(p/'keeper').read_bytes(),0o700)
inner('probe',(p/'probe').read_bytes(),0o755)
tools=p/'tools.json'
assert r.sha(tools)=='193ff803d53d1be9bc030d398338e5838f5d304d1af0960073c54ffaa9e9b20d'
for name,digest in json.loads(tools.read_text()).items():
    path=p/'files'/name
    assert r.sha(path)==digest
    data=path.read_bytes()
    if name=='var/lib/dpkg/status':
        # Register the installed dependency closure of tree, not the donor disk.
        parts=[part for part in data.decode().split('\n\n')
               if part.split('\n')[0].split(': ')[-1] in ('libc6','gcc-14-base','libgcc-s1')]
        assert len(parts)==3
        inner(name,'\n\n'.join(parts)+'\n\n')
        for part in parts:
            pkg=part.splitlines()[0].split()[-1]
            inner('var/lib/dpkg/info/'+pkg+':arm64.list','/.\n')
    elif name.startswith('usr/lib/aarch64-linux-gnu/'):
        if name not in rows:
            put(name,data,0o755)
    elif name=='usr/bin/ip':
        put('usr/bin/ct-ip',data,0o755)
    elif name=='usr/sbin/nft':
        put(name,data,0o755)
    else:
        inner(name,data,0o755 if data[:4]==b'\x7fELF' else 0o644)
for name in ['bin','lib','sbin','usr/lib/ld-linux-aarch64.so.1','usr/sbin/init','etc/os-release','var/run']:
    rows['seed/'+name]=rows[name]
for app in ('sh cat ls id grep echo tr test [ sleep mkdir chown chmod rm mv cp awk cut head tail sort '
            'basename dirname wc uname hostname sed touch find ln pwd readlink timeout env mount '
            'true false stat ps date free df du getconf xargs mktemp dd sync').split():
    link('seed/usr/bin/'+app,'busybox')
link('seed/usr/lib/apt/methods/https','http')
for folder in ('dev proc sys root tmp run home/lab var/log var/lib/apt/lists/partial var/cache/apt/archives/partial '
               'var/lib/dpkg/updates var/lib/dpkg/triggers var/lib/dpkg/parts var/lib/dpkg/alternatives '
               'etc/apt/apt.conf.d etc/apt/preferences.d etc/apt/sources.list.d etc/apt/trusted.gpg.d '
               'etc/dpkg/dpkg.cfg.d var/log/apt usr/libexec etc/sudoers.d var/lib/apt/periodic').split():
    directory('seed/'+folder)
for name in ['etc/systemd/system.conf','etc/machine-id','etc/nsswitch.conf']:
    rows['seed/'+name]=rows[name]
edit('seed/etc/nsswitch.conf','hosts: files','hosts: files dns')
inner('etc/passwd',text('etc/passwd')+'_apt:*:42:65534::/nonexistent:/bin/false\n')
inner('etc/group',text('etc/group')+'sudo:x:27:lab\n')
inner('etc/hosts',text('etc/hosts').replace('s20-resident','ct1'))
inner('etc/hostname','ct1\n')
inner('etc/ssh/host',secret.read_bytes(),0o600)
inner('etc/ssh/lab.pub',public)
inner('etc/ssh/sshd_config',text('etc/ssh/sshd_config').split('AllowUsers')[0].replace('Port 2222','Port 2223')+
      'AllowUsers lab\nAuthenticationMethods publickey\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n'
      'PermitRootLogin no\nDisableForwarding yes\nPermitUserRC no\nUsePAM no\nLoginGraceTime 12\nMaxStartups 3\n')
inner('etc/apt/sources.list','deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian trixie main\n')
inner('etc/apt/apt.conf','''Acquire::ForceIPv4 "true";
Acquire::Languages "none";
Acquire::Retries "1";
Acquire::https::Timeout "15";
APT::Update::Error-Mode "any";
APT::Architecture "arm64";
Dir::Cache::pkgcache "";
Dir::Cache::srcpkgcache "";
''')
inner('etc/sudoers','Defaults env_reset\nroot ALL=(ALL:ALL) ALL\nlab ALL=(ALL:ALL) NOPASSWD: ALL\n',0o440)
inner('etc/pam.d/sudo','auth required pam_deny.so\naccount required pam_unix.so\nsession required pam_limits.so\n')
inner('inside',(here/'inside').read_bytes(),0o755)
for phase in ('first','second'):
    inner(units+phase+'.target','[Unit]\nDefaultDependencies=no\nWants='+phase+'.service\n')
    inner(units+phase+'.service','[Unit]\nDefaultDependencies=no\n[Service]\nType=simple\nTasksMax=infinity\nOOMPolicy=continue\n'
          'ExecStart=/bin/sh /inside '+phase+'\nStandardOutput=null\nStandardError=null\n')
directory('ct')
for path in list(rows):
    for parent in Path(path).parents:
        directory(str(parent))
# Read only the pinned identity at both ends. No discovery in the builder.
linkfile=p/'connect.sh'
linkfile.write_text((base/'client.in').read_text().replace('BOUND_HOST',str(peer['WIFI_PC'])))
linkfile.chmod(0o700)
(p/'ct1-client').write_text((here/'client.py').read_text().replace('BOUND_HOST',str(peer['WIFI_PC'])))
(p/'ct1-client').chmod(0o700)
(p/'duration').write_text('552\n')
raw=r.archive(rows)
assert dict(read(raw))==rows
fast='fast' in sys.argv
packed=sp.check_output(['zstd','-q','-T1','-3' if fast else '-19','--check','-c'],input=raw)
assert sp.check_output(['zstd','-dc'],input=packed)==raw
(c/('test.zst' if fast else 'initrd.gz')).write_bytes(packed)
print('entries',len(rows),'raw',len(raw),'compressed',len(packed))
