"""Check and perturb receipts emitted by the full-time ARM64 UFS fixture."""
from read_pair import record,join,check
import hashlib
import json
from pathlib import Path
import re
import sys


def reject(call,*args,**kw):
    try:
        call(*args,**kw)
    except ValueError:
        return
    raise ValueError('accepted invalid evidence')


def test(root):
    seed=json.loads((root/'fixture.json').read_text())
    nonce=hashlib.sha256((root/'nonce').read_bytes()).hexdigest()
    rows=[]
    for role in ('write','cold'):
        log=(root/(role+'.log')).read_text()
        boot=re.search('VM id=(.*)',log)[1]
        kw=dict(log=log,boot=boot,role=role,key=bytes(32),census=seed,nonce=nonce)
        row=record(**kw)
        rows.append(row)
        for delta in (dict(boot=boot[:-1]+('1' if boot[-1]=='0' else '0')),
                      dict(key=bytes([1])*32),dict(nonce='0'*64),
                      dict(role='cold' if role=='write' else 'write'),
                      dict(census=seed|dict(lib_inode=0)),dict(census=seed|dict(map_sha256='0'*64)),
                      dict(log=log+'\nBV2 L2 s2-6='+'0'*64),dict(log=log.replace('s2-4','s2-7'))):
            reject(record,**(kw|delta))
        print({k:v for k,v in row.items() if k not in ('post','boot')})
    a,b=rows
    join(a,b)
    reject(join,a,b|dict(boot=a['boot']))
    reject(join,a,b|dict(post=bytes(32)))
    reject(join,b,a)
    print('VM receipts and 19 rejection cases passed')


if __name__=='__main__':
    test(Path(sys.argv[1]))
