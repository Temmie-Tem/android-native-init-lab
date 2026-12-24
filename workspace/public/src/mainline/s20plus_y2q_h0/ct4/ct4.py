"""Build the CT4 RAM delta using only the audited CT3 archive and pinned local files."""
from pathlib import Path
import shutil
import subprocess as sp
import sys
import os

from prepare import r, p, c, b, old, record, src, base, server, pins, read
from network import wire
ct3=src.parent/'ct3'
shared=src/'shared'
sys.path.insert(0,str(shared))
from apply import bounded
sys.path.insert(0,str(server/'port'))
from server5_keys import parse


def key(name):
    k=p/'keys'/name
    if not k.exists():
        b.run('ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',k)
    return k


def make():
    assert r.sha(p/'ct3.zst')=='4ff4141be4b6cd257882a42d74880c3ff382ef5a910e6af6def5beefe71f6d16'
    rows=dict(read(sp.check_output(['zstd','-dc',p/'ct3.zst'])))
    def put(path,content,mode=0o644):
        rows[path]=(content if type(content)==bytes else content.encode(),0o100000|mode,0,0,0)
    def edit(name,a,b):
        text=rows[name][0].decode()
        assert text.count(a)==1,(name,a)
        put(name,text.replace(a,b),rows[name][1]&0o777)
    def inner(path,content,mode=0o644):
        put('seed/'+path,content,mode)

    # Replace every build-specific credential. The input public operator list
    # must still be the one enrolled in CT3.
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

    wire(rows,put,inner,edit)
    (p/'ct1-client').write_bytes((src/'client.py').read_bytes())
    (p/'ct1-client').chmod(0o700)
    put('etc/test-known',(p/'keys/ct-known').read_bytes())
    put('etc/build-epoch','1798070400\n')
    put('nettime.py',(shared/'nettime.py').read_bytes())
    code=(src/'selftest.py').read_text().replace('# REQUEST_FUNCTIONS',(ct3/'requests.py').read_text())
    code=code.replace('str(int(time.time()))','str(time.time_ns())')
    put('selftest.py',code)
    edit('seed/observe.py','([0-9]{10})','([0-9]{19})')
    edit('seed/observe.py','stamp.timestamp()-int(marker[1])','stamp.timestamp()-int(marker[1])/1_000_000_000')
    for name in ('testpeer','outage','supervise','telemetry','ct1-read'):
        put('usr/bin/'+name,(src/name).read_bytes(),0o755 if name=='ct1-read' else 0o700)
    inner('etc/profile','if test -t 0; then /usr/bin/python3 -IB /banner.py; fi\n')
    inner('banner.py',(shared/'banner.py').read_bytes())
    inner('etc/systemd/journald.conf',(shared/'journald.conf').read_bytes())
    inner('opt/honeydispatch/retention.py',(shared/'retention.py').read_bytes())
    files=['opt/honeydispatch/honeypot/'+name+'.py' for name in ['app','log_store']]
    files.append('etc/systemd/system/honey-app.service')
    for name,data in zip(files,bounded(*(rows['seed/'+key][0].decode() for key in files)),strict=True):
        inner(name,data)
    # Same isolation and UID mapping as CT3. Separate the journal from /run.
    tool=p/'tmp/keeper.c'
    shutil.copyfile(src.parent/'ct1/keeper.c',tool)
    b.run('patch','--batch','--fuzz=0','-s',tool,src.parent/'ct2/keeper.patch')
    oldline='    REQUIRE(mkdir("/run/sshd",0755)==0);'
    assert tool.read_text().count(oldline)==1
    tool.write_text(tool.read_text().replace(oldline,'''    REQUIRE(mkdir("/run/log",0755)==0);
    REQUIRE(mount("tmpfs","/run/log","tmpfs",safe,"size=8m,nr_inodes=128,mode=755")==0);
'''+oldline))
    b.run('aarch64-linux-gnu-gcc','-Os','-s','-Wall','-Wextra','-Werror',tool,'-o',p/'keeper')
    b.run('file',p/'keeper',c/'ramfs/init')
    put('keeper',(p/'keeper').read_bytes(),0o700)
    for path in list(rows):
        for parent in Path(path).parents:
            rows.setdefault(str(parent),(b'',0o40755,0,0,0))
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
