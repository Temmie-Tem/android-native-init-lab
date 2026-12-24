"""Offline six-hour replay using actual sensor fields and generated scripts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
import os
import py_compile
import subprocess as sp
import sys
import warnings

import six
from six import b,base,here
d=b.p
assert __debug__ and not (d/'power-profile').exists()
short,half,operators,raw=map(lambda x:Path(x).resolve(),sys.argv[2:])
tests=base/'tests'
os.nice(10)
assert int((d/'duration').read_text())==21600
assert int((d/'return_seconds').read_text())==21708
with TemporaryDirectory() as tmp:
    for path in list(here.glob('*.py'))+[d/'s20']:
        py_compile.compile(str(path),cfile=tmp+'/test.pyc',doraise=True)
    for path in here.glob('*.sh'):
        if path.name=='monitor.sh':
            continue # continuation of base monitor, checked at assembly
        sp.run(['bash','-n',path],check=True)

def run(name,*args):
    with (d/(name+'.log')).open('wb') as log:
        sp.run([sys.executable,'-B',tests/(name+'.py'),*args],check=True,stdout=log,stderr=sp.STDOUT,timeout=100)
run('reproduce',d,short,operators)
run('time_and_logs')
run('recorded',d,raw)
ref=six.match_half(half)
rows=dict(b.r.read(sp.check_output(['zstd','-dc',b.c/'initrd.gz'])))
assert b.runtime(half,loader_only=True).endswith((d/'obj-board'/b.IMAGE).read_bytes())
for kind in ('board','model'):
    for name in ('.config','System.map'):
        assert (d/('obj-'+kind)/name).read_bytes()==(half/('obj-'+kind)/name).read_bytes()
identity={'init','etc/ssh/host','etc/ssh/lab.pub','etc/test-known','seed/etc/ssh/host','seed/etc/ssh/lab.pub'}
duration={'seed/inside','usr/bin/periodic','usr/bin/telemetry','usr/bin/supervise','usr/bin/testpeer'}
assert ref.keys()==rows.keys()
assert {k for k in rows if rows[k]!=ref[k]}==identity|duration
for k in rows:
    assert rows[k][1:]==ref[k][1:]
for k in duration:
    assert rows[k][0]==ref[k][0].replace(b'1800',b'21600').replace(b'1808',b'21608')
for k in ('client','host.openssh','ct-host','ct-operator'):
    assert (d/'keys'/k).read_bytes()!=(half/'keys'/k).read_bytes()
print('Identical v13h kernel, configs and maps. RAM entries',len(rows),'fresh identity',len(identity),'duration only',len(duration))

def replay(path,changes,argv):
    code=path.read_text()
    for before,after in changes:
        assert before in code,before
        code=code.replace(before,after)
    saved=sys.argv
    try:
        sys.argv=[str(path),*map(str,argv)]
        exec(compile(code,str(path),'exec'),dict(__file__=str(path)))
    finally:
        sys.argv=saved

# Replay both the late watch boundary and a complete session (2,159 scheduled beats).
for start,count in [('21585.2',2),('10.2',2159)]:
    replay(tests/'client.py',[('1785.2',start),('cap==1800','cap==21600'),('2 if cap==',str(count)+' if cap==')],[d])
with TemporaryDirectory() as tmp:
    code=(tests/'replay.c').read_text().replace('1850 * HZ','21650 * HZ').replace('1800 * HZ','21600 * HZ')
    file=Path(tmp)/'six.c'
    file.write_text(code)
    replay(tests/'stay.py',[('server_end=1800','server_end=21600'),("here/'replay.c'",repr(str(file)))],[raw,d])
repair=base.parent/'server/tests/repair.py'
replay(repair,[("Path(__file__).resolve().parents[1]/'port/server5_repair.sh'","Path("+repr(str(base/'guest/repair.sh'))+")")],[])

# Certificate validity is distinct from trust. Never dump names, certificates or keys.
from cryptography import x509
with warnings.catch_warnings():
    warnings.simplefilter('ignore')
    bundle=x509.load_pem_x509_certificates(rows['seed/etc/ssl/certs/ca-certificates.crt'][0])
epoch=int(rows['etc/build-epoch'][0])
stamp=datetime(2026,12,25,tzinfo=timezone.utc).timestamp()
def bounds(cert):
    return cert.not_valid_before_utc.timestamp(),cert.not_valid_after_utc.timestamp()
active=[hi for lo,hi in map(bounds,bundle) if lo<=stamp<=hi]
assert len(bundle)==150 and all(t>stamp+21600 for t in active)
print('Build UTC floor',datetime.fromtimestamp(epoch,timezone.utc).date(),'CA dates valid at start',len(active),
      'of',len(bundle),'first future expiry UTC',datetime.fromtimestamp(min(active),timezone.utc).date())
for n in ['mirror.pem','ca.pem']:
    low,high=bounds(x509.load_pem_x509_certificate((d/'tmp/tls'/n).read_bytes()))
    assert low<=1798110000 and high>1798110000+21600
assert all(b'cert-v01@' not in rows[k][0] for k in ('seed/etc/ssh/lab.pub','etc/ssh/lab.pub'))
assert not any(k.endswith('.timer') for k in rows)
print('TLS fixture spans six hours. SSH plain pinned keys. No systemd calendar timers.')

# Check Debian signatures against exactly the shipped archive keyring.
# Consume identifiers only in memory and print aggregate date counts.
with TemporaryDirectory() as tmp:
    keyring=Path(tmp)/'archive.gpg'
    keyring.write_bytes(rows['seed/usr/share/keyrings/debian-archive-keyring.gpg'][0])
    release=Path(os.environ['H'])/'debs-20261224/InRelease'
    assert b'\nCodename: trixie\n' in release.read_bytes() and b'\nValid-Until:' not in release.read_bytes()
    opts=['--homedir',tmp,'--keyring',str(keyring)]
    res=sp.run(['gpgv',*opts,'--status-fd','1',release],stdout=sp.PIPE,stderr=sp.DEVNULL,timeout=12)
    assert res.returncode==0, res.returncode
    valid={}
    for line in res.stdout.splitlines():
        if line.startswith(b'[GNUPG:] VALIDSIG '):
            parts=line.split()
            valid[parts[2]]=int(parts[5])
    assert valid
    meta=sp.run(['gpg','--batch','--no-options','--no-default-keyring',*opts,
                 '--with-colons','--list-keys'],stdout=sp.PIPE,stderr=sp.DEVNULL,timeout=10)
    assert meta.returncode==0
    expiry={}
    for line in meta.stdout.splitlines():
        col=line.split(b':')
        if col[0] in (b'pub',b'sub'):
            end=int(col[6] or '0')
        elif col[0]==b'fpr':
            expiry[col[9]]=end
    live=sum(all(v==0 or v>stamp+21600 for v in (expiry[k],valid[k])) for k in valid)
    assert live
    print('Retained InRelease signatures',len(valid),'current through end',live)
