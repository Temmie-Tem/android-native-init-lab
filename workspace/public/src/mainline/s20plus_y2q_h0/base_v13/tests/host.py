"""Offline cross-checks on both complete production identities and templates."""
from pathlib import Path
import ipaddress
import json
import py_compile
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

tests=Path(__file__).resolve().parent
src=tests.parent
sys.path.insert(0,str(src))
from config import DURATIONS, HASH, IMAGE
from power import plan, TRIALS
from ramdisk import read, sha

assert __debug__
short,long,raw,operator,donor=map(Path,sys.argv[1:])
with TemporaryDirectory() as tmp:
    for file in src.rglob('*.py'):
        py_compile.compile(str(file),cfile=str(Path(tmp)/'check.pyc'),doraise=True)
    for file in list(src.glob('guest/*'))+list(tests.glob('vm-*'))+[src/'check.sh']:
        if file.read_bytes().startswith(b'#!/bin/'):
            sp.run(['bash' if file.suffix=='.sh' else 'dash','-n',file],check=True)
    for name in TRIALS:
        delta=plan(name)
        sp.run(['patch','--dry-run','--batch','--fuzz=0','-s','-p1'],input=delta.encode(),cwd=src,check=True)
    print('host script syntax and trial patch anchors valid, no power trial built')

def check(out,case,donor):
    assert int((out/'duration').read_text())==DURATIONS[case]
    for test,args in [('time_and_logs',[]),('client',[out]),('recorded',[out,raw]),
                      ('stay',[raw,out]),('reproduce',[out,donor,operator])]:
        with (out/(test+'.log')).open('wb') as log:
            sp.run([sys.executable,'-B',tests/(test+'.py'),*args],stdout=log,stderr=sp.STDOUT,check=True)
    data=dict(read(sp.check_output(['zstd','-dc',out/'candidate/initrd.gz'])))
    policy=data['usr/bin/net'][0].decode()
    for dev in ('cth','testh'):
        prefix='iifname "'+dev+'" '
        block=policy.split(prefix+'ip daddr { ',1)[1].split(' } drop')[0]
        networks={str(ipaddress.IPv4Network(n)) for n in block.split(', ')}
        for addr,mask in ((10<<24,8),((172<<24)+(16<<16),12),((192<<24)+(168<<16),16)):
            assert str(ipaddress.IPv4Network((addr,mask))) in networks
        assert policy.index(prefix+'oifname "wlan0" ip daddr $resolver tcp dport 53 accept')<policy.index(prefix+'ip daddr { ')
    assert policy.index('iifname "cth" ip daddr { ')<policy.index('tcp dport { 80, 443 } accept')
    assert 'ct direction reply ct state established accept' in policy
    assert 'iifname "cth" drop' in policy and 'policy drop;' in policy
    assert data['seed/etc/ssh/sshd_config']==data['etc/inner-sshd.conf']
    for item in (b'MaxAuthTries 3',b'LoginGraceTime 20',b'MaxStartups 4:50:10',b'AuthenticationMethods publickey'):
        assert item in data['etc/inner-sshd.conf'][0].splitlines()
    assert b'check banner 16' in data['usr/bin/supervise'][0].split(b'group=second;')[1]
    assert b'beat\n' not in data['usr/bin/periodic'][0]
    assert b'periodic' in data['usr/bin/supervise'][0]
    assert data['seed/ct-step'][0]==(src/'guest/ct-step').read_bytes()
    assert data['seed/ct-step'][0].count(b'chmod 4755 /usr/bin/sudo')==1
    assert b'sudo -n id -u' in data['selftest.py'][0]
    assert not any(data[name][0].find(b'@CAP@')>=0 for name in data)
    return data

a=check(short,'short',donor)
b=check(long,'half-hour',short)
assert set(a)==set(b)
different={k for k in a if a[k]!=b[k]}
expected={'init','etc/ssh/host','etc/ssh/lab.pub','etc/test-known','seed/etc/ssh/host','seed/etc/ssh/lab.pub',
          'seed/inside','usr/bin/testpeer','usr/bin/supervise','usr/bin/periodic','usr/bin/telemetry'}
assert different==expected,different^expected
assert a['seed/etc/ssh/lab.pub'][0].splitlines()[1:]==b['seed/etc/ssh/lab.pub'][0].splitlines()[1:]
for part in ('host.openssh','client','ct-operator','ct-host'):
    assert len({sha(root/'keys'/part) for root in (short,long,donor)})==3
assert len({json.loads((p/'packaged/pair.json').read_text())['nonce'] for p in (short,long,donor)})==3
for kind in HASH:
    assert all(sha(p/('obj-'+kind)/IMAGE)==HASH[kind] for p in (short,long))
print('identical production kernel and model, distinct host/client keys, fixed operator list')
print('archive differences',len(different),'of',len(a),'entries, identity and duration only')
print('bound DNS precedes private drops on both links, replies and public egress checked')
