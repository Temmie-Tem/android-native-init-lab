"""Build the CT3 RAM delta using only the audited CT2 archive and pinned local files."""
from pathlib import Path
import ipaddress
import subprocess as sp
import sys
import os

from prepare import r, p, c, b, old, record, src, base, server, pins, read
from workload import payload
from render_client import install
sys.path.insert(0,str(server/'port'))
from server5_keys import parse


def key(name):
    k=p/'keys'/name
    if not k.exists():
        b.run('ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',k)
    return k


def make():
    assert r.sha(p/'ct2.zst')=='a26fb4fe89fd9e851a40ce81f35eb01054581229cacabfd1a7095b27eba49d29'
    rows=dict(read(sp.check_output(['zstd','-dc',p/'ct2.zst'])))
    def put(path,content,mode=0o644):
        rows[path]=(content if type(content)==bytes else content.encode(),0o100000|mode,0,0,0)
    def edit(name,a,b):
        text=rows[name][0].decode()
        assert text.count(a)==1,(name,a)
        put(name,text.replace(a,b),rows[name][1]&0o777)
    def inner(path,content,mode=0o644):
        put('seed/'+path,content,mode)

    # Replace every build-specific credential. The input public operator list
    # must still be the one enrolled in CT2.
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

    payload(Path(os.environ['HD_SOURCE']),Path(os.environ['HD_PY']),p/'tmp',inner)
    for name in ('supervise','ct1-read','outage'):
        put('usr/bin/'+name,(src/name).read_bytes(),0o755 if name=='ct1-read' else 0o700)
    # Keep CT2 NAT. Only the operator PC on the original WLAN can reach nginx.
    edit('usr/bin/net','2223, 8080','2223, 18080')
    edit('usr/bin/net','tcp dport 8080 dnat','tcp dport 18080 dnat')
    # Prevent the automatic reassociate attempt from shortening a deliberate outage.
    edit('repair.sh','if [ -f /run/net/virtio-model ]; then',
         'if [ -f /run/ct3-down ]; then :; elif [ -f /run/net/virtio-model ]; then')
    edit('repair.sh','[ "$((tries%6))" = 0 ]','[ ! -f /run/ct3-down ] && [ "$((tries%6))" = 0 ]')
    del rows['seed/ct2-web.deb']
    for name in ('inside','ct-step'):
        inner(name,(src/name).read_bytes(),0o755)
    inner('etc/lab-peer',rows['etc/lan-pc'][0],0o600)
    for role in ['passwd','group']:
        k='seed/etc/'+role
        data=rows[k][0].decode()
        for user,uid in [('hdapp',981),('hdproxy',982)]:
            assert user+':' not in data
            data+=f'{user}:*:{uid}:{uid}::/:/bin/false\n' if role=='passwd' else f'{user}:x:{uid}:\n'
        put(k,data)
    for phase in ('second','third'):
        edit('seed/etc/systemd/system/'+phase+'.target','Wants=ct-ssh.service',
             'Wants=honey-proxy.service ct-ssh.service')
    rows['seed/var/lib/hdlogs']=(b'',0o40755,0,0,0)
    # The container launcher, USB and boot guardian are the CT2 bytes.
    (p/'keeper').write_bytes(rows['keeper'][0])
    for path in list(rows):
        for parent in Path(path).parents:
            rows.setdefault(str(parent),(b'',0o40755,0,0,0))
    peer=ipaddress.IPv4Address(rows['etc/lan-pc'][0].decode().strip())
    install(p,peer)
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
