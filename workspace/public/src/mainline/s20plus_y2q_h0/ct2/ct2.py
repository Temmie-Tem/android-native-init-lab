"""Build the CT2 RAM delta using only the audited CT1 archive and pinned local files."""
from pathlib import Path
from collections import Counter
import re
import ipaddress
import shutil
import subprocess as sp
import sys
import os

from prepare import r, p, c, b, old, record, src, base, server, pins, read
ct1=src.parent/'ct1'
sys.path.insert(0,str(server/'port'))
from server5_keys import parse


def key(name):
    k=p/'keys'/name
    if not k.exists():
        b.run('ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',k)
    return k


def web_package():
    """This package installs offline so even an APT failure tests systemd."""
    root=p/'tmp/web'
    files={'DEBIAN/control':b'''Package: ct2-web
Version: 1.0
Architecture: all
Maintainer: CT2 Lab
Description: RAM-only BusyBox HTTP test with a systemd unit
''', 'usr/share/ct2-web/index.html':b'CT2 READY\n',
           'usr/lib/systemd/system/ct2-web.service':(src/'web.service').read_bytes()}
    for k,data in files.items():
        f=root/k
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(data)
        f.chmod(0o644)
        for parent in f.parents:
            parent.chmod(0o755)
            if parent==root:
                break
    out=p/'tmp/ct2-web.deb'
    b.run('dpkg-deb','--root-owner-group','-Zgzip','--build',root,out,
          env=dict(os.environ,SOURCE_DATE_EPOCH='1798070400'))
    return out.read_bytes()


def make():
    assert r.sha(p/'ct1.zst')=='1e960fbf972e799b54503f8b6d8295a1be50cf2f3c6dbb5a1f39446877f4cd1d'
    rows=dict(read(sp.check_output(['zstd','-dc',p/'ct1.zst'])))
    def put(path,content,mode=0o644):
        rows[path]=(content if type(content)==bytes else content.encode(),0o100000|mode,0,0,0)
    def link(path,target):
        rows[path]=(target.encode(),0o120777,0,0,0)
    def edit(name,a,b):
        text=rows[name][0].decode()
        assert text.count(a)==1,(name,a)
        put(name,text.replace(a,b),rows[name][1]&0o777)
    def inner(path,content,mode=0o644):
        put('seed/'+path,content,mode)

    # Replace every build-specific credential. The input public operator list
    # must still be the one enrolled in CT1.
    operator=parse(Path(sys.argv[3]).read_bytes())
    assert operator and rows['seed/etc/ssh/lab.pub'][0]==parse((old/'keys/ct-operator.pub').read_bytes()+operator)
    h=key('ct-host')
    user=key('ct-operator')
    inner('etc/ssh/host',h.read_bytes(),0o600)
    inner('etc/ssh/lab.pub',parse(user.with_suffix('.pub').read_bytes()+operator))
    (p/'keys/ct-known').write_bytes(b'ct1 '+h.with_suffix('.pub').read_bytes())
    put('etc/ssh/host',(r.keys/'host.openssh').read_bytes(),0o600)
    put('etc/ssh/lab.pub',(r.keys/'client.pub').read_bytes())
    r.init()
    put('init',(c/'ramfs/init').read_bytes(),0o755)
    assert rows['usr/bin/memlat'][0]==(c/'ramfs/memlat').read_bytes()
    for name in ('host.openssh','client','ct-host','ct-operator'):
        assert (old/'keys'/name).read_bytes()!=(r.keys/name).read_bytes()

    bundle='seed/etc/ssl/certs/ca-certificates.crt'
    conf=p/'tmp/openssl.cnf'
    assert r.sha(conf)=='a65a2cb9f4ee8ffdc7ef4f0ac600c0bdafb95b7b1ab457188ac610a62f5ad6b3'
    inner('etc/ssl/openssl.cnf',conf.read_bytes())
    for name,target in [('cert.pem','certs/ca-certificates.crt'),('certs','certs'),('openssl.cnf','openssl.cnf')]:
        link('seed/usr/lib/ssl/'+name,'/etc/ssl/'+target)
    certs=re.findall(rb'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----\n?',rows[bundle][0],re.S)
    assert b''.join(certs).strip()==rows[bundle][0].strip() and certs
    counts=Counter()
    for i,cert in enumerate(certs):
        subject=sp.check_output(['openssl','x509','-subject_hash','-noout'],input=cert).decode().strip()
        assert re.fullmatch('[a-f0-9]{8}',subject)
        pem=f'ca-{i}.pem'
        inner('etc/ssl/certs/'+pem,cert)
        link('seed/etc/ssl/certs/'+subject+'.'+str(counts[subject]),pem)
        counts[subject]+=1
    print('CA anchors',len(certs),'hashes',len(counts))
    for name in ('supervise','ct1-read'):
        put('usr/bin/'+name,(src/name).read_bytes(),0o700 if name=='supervise' else 0o755)
    # Same LAN-only forwarding policy as CT1. The only additional DNAT is
    # the small static web response, restricted to the bound PC.
    edit('usr/bin/net','tcp dport 2223 ct status dnat','tcp dport { 2223, 8080 } ct status dnat')
    edit('usr/bin/net','tcp dport 2223 dnat to $inside','tcp dport 2223 dnat to $inside\n  iifname "wlan0" ip saddr $peer ip daddr $phone tcp dport 8080 dnat to $inside')
    inner('inside',(src/'inside').read_bytes(),0o755)
    inner('ct-step',(src/'ct-step').read_bytes(),0o755)
    inner('ct2-web.deb',web_package())
    units='etc/systemd/system/'
    inner(units+'ct-ssh.service','''[Unit]
DefaultDependencies=no
[Service]
ExecStart=/usr/sbin/sshd -D -e -f /etc/ssh/sshd_config
Restart=on-failure
RestartSec=2
StandardOutput=null
StandardError=null
''')
    for phase in ['second','third']:
        inner(units+phase+'.target',f'[Unit]\nDefaultDependencies=no\nWants=ct-ssh.service {phase}.service\n')
        inner(units+phase+'.service',f'''[Unit]
DefaultDependencies=no
After=ct-ssh.service
[Service]
Type=simple
TasksMax=infinity
OOMPolicy=continue
ExecStart=/bin/sh /inside {phase}
StandardOutput=null
StandardError=null
''')
    # Prevent a package transaction from consuming the entire trial.
    edit('seed/etc/apt/apt.conf','Acquire::Retries "1";','Acquire::Retries "0";')
    tool=p/'tmp/keeper.c'
    shutil.copyfile(ct1/'keeper.c',tool)
    b.run('patch','--batch','--fuzz=0','-s',tool,src/'keeper.patch')
    b.run('aarch64-linux-gnu-gcc','-Os','-s','-Wall','-Wextra','-Werror',tool,'-o',p/'keeper')
    b.run('file',p/'keeper',c/'ramfs/init')
    put('keeper',(p/'keeper').read_bytes(),0o700)
    for path in list(rows):
        for parent in Path(path).parents:
            rows.setdefault(str(parent),(b'',0o40755,0,0,0))
    peer=ipaddress.IPv4Address(rows['etc/lan-pc'][0].decode().strip())
    client=p/'ct1-client'
    client.write_text((src/'client.py').read_text().replace('BOUND_HOST',str(peer)))
    client.chmod(0o700)
    (p/'duration').write_text('552\n')
    raw=r.archive(rows)
    assert dict(read(raw))==rows
    fast=sys.argv[4:] == ['fast']
    packed=sp.check_output(['zstd','-q','-T1','-3' if fast else '-19','--check','-c'],input=raw)
    assert sp.check_output(['zstd','-dc'],input=packed)==raw
    (p/'test.zst' if fast else c/'initrd.gz').write_bytes(packed)
    print('entries',len(rows),'raw',len(raw),'compressed',len(packed))


if __name__=='__main__':
    if sys.argv[3:] == ['package']:
        for target in pins:
            assert r.sha(p/('obj-'+target)/'.config')==pins[target]
            rel=f'obj-{target}/arch/arm64/boot/Image'
            assert r.sha(p/rel)==record[rel]['sha256']
        b.package(p)
    else:
        make()
