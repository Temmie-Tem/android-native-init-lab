"""Deterministic boundary cases. No sockets or host clock actions."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os
import re
import stat
import struct
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'shared'))
import banner
import nettime as n
import retention

epoch=1798070400
s=n.NSEC
token=bytes(range(8))


def reject(name,fn,*args):
    try:
        fn(*args)
    except ValueError as e:
        assert 'check='+name+' value=' in str(e) and 'limit=' in str(e),name
    else:
        raise AssertionError('missing refusal '+name)


def packet(when=epoch+60,version=4,leap=0,layer=2,mode=4):
    stamp=struct.pack('!II',(when+n.EPOCH)&0xffffffff,1<<31)
    return bytes([leap*64+version*8+mode,layer])+bytes(22)+token+stamp+stamp


for when in (epoch,epoch+n.YEAR,2085978495,2085978497):
    floor=epoch if when<2000000000 else 2085900000
    for version in (3,4):
        for leap in (0,1,2):
            for layer in (1,15):
                assert n.estimate(packet(when,version,leap,layer),token,0,s//4,floor)==when*s+375000000
for label,opts in [('stratum',dict(layer=0)),('stratum',dict(layer=16)),('leap',dict(leap=3)),
                   ('mode',dict(mode=3)),('version',dict(version=2)),('age_s',dict(when=epoch-1)),
                   ('age_s',dict(when=epoch+n.YEAR+1))]:
    reject(label,n.estimate,packet(**opts),token,0,10,epoch)
reject('origin',n.estimate,packet(),token[::-1],0,10,epoch)
reject('bytes',n.estimate,packet()[:-1],token,0,10,epoch)
reject('timestamp',n.estimate,packet()[:-8]+bytes(8),token,0,10,epoch)
reject('network_ms',n.estimate,packet(),token,0,2*s+1,epoch)
reject('service_ms',n.estimate,packet()[:-8]+packet(epoch+65)[-8:],token,0,2*s,epoch)
assert n.agree([(1,1,0),(2,2,s),(3,3,2*s)])==(s,3,2*s)
for sample in [[(1,1,0),(2,2,1)],[(1,1,0),(1,2,1),(2,3,2)],[(1,1,0),(2,1,1),(3,2,2)],
               [(1,1,0),(2,2,1),(3,3,2*s+1)]]:
    reject('quorum',n.agree,sample)
reject('split_ms',n.agree,[(i,i,0 if i<3 else 4*s) for i in range(6)])
with redirect_stdout(StringIO()):
    assert n.agree([(1,1,0),(2,2,0),(3,3,0),(4,4,999*s)])==(0,3,0)

# The step includes fractions and elapsed boot time, even with a long scheduler delay.
target=(epoch+41)*s+725000001
with patch.object(n,'collect',return_value=(epoch*s,3,100)), \
     patch.object(n,'boot',side_effect=[target-epoch*s,target-epoch*s+500]), \
     patch.object(time,'time_ns',side_effect=[s,target+500]), \
     patch.object(time,'clock_settime_ns') as step:
    assert 'residual_us=0' in n.sync(epoch)
    step.assert_called_once_with(time.CLOCK_REALTIME,target)
for uid,mode,ok in [(0,0o100644,True),(1000,0o100600,False),(0,0o100666,False),(0,stat.S_IFLNK,False)]:
    with patch.object(os,'stat',return_value=SimpleNamespace(st_uid=uid,st_mode=mode,st_mtime=epoch+100)):
        if ok:
            assert n.floor(epoch,'stamp')==epoch+100
        else:
            reject('sync_stamp',n.floor,epoch,'stamp')
print('NTP era, fractions, validation, consensus, replay, split and trusted floor checks passed')

with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    active=folder/'live.active.jsonl'
    active.write_bytes(b'active')
    pattern=re.compile(r'\d+[.]sealed[.]jsonl')
    (folder/'99.sealed.jsonl').symlink_to(active)
    for i in range(60):
        f=folder/f'{i}.sealed.jsonl'
        f.write_bytes(bytes(8192))
        os.utime(f,(time.time()-60+i,)*2)
        retention.prune(folder,pattern,budget=3*8192,count=5)
    assert sorted(f.name for f in folder.glob('*.sealed.jsonl'))==['57.sealed.jsonl','58.sealed.jsonl','59.sealed.jsonl','99.sealed.jsonl']
    assert retention.prune(folder,pattern,count=1)==2
    assert retention.prune(folder,pattern,age=0)==1
    assert active.read_bytes()==b'active' and (folder/'99.sealed.jsonl').is_symlink()
print('rotation, age, count, bytes, active file and symlink checks passed')

with patch.object(time,'clock_gettime',return_value=40),patch.object(Path,'read_text',return_value='header\n'):
    s20=banner.render('sample_s=38 deadline_s=552 peak_mc=40400 soc256=25603 uv=4316718 storage=RAM last_stop=supervisor-test source=ntp step_ms=758 residual_us=-3')
    assert '512 s' in s20 and '100.01%' in s20 and '40.4 C' in s20
    s22=banner.render('server7 remaining_s=23 cpu_mc=40100 disk=C last_stop=clean check=private source=ntp step_ms=999')
    assert '23 s' in s22 and '40.1 C' in s22 and 'storage C' in s22 and 'clean' in s22
    for form in (s20,s22,banner.render('sample_s=39 disk=private last_stop=private source=private')):
        assert 'private' not in form
    assert 'stale' in banner.render('sample_s=23')
print('banner allowlist, staleness, gauge edge and server7 fields passed')
