"""Check and perturb receipts emitted by the full-time ARM64 UFS fixture."""
from read_pair import record,join,check
import hashlib
import hmac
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


def perturb(kw, offset):
    """A valid MAC cannot turn a contradictory guest claim into a success."""
    log=kw['log']
    body=bytearray(b''.join(bytes.fromhex(re.search('s2-%d=(.*)'%i,log)[1]) for i in range(8)))
    body[offset]^=1
    mac=hmac.digest(kw['key'],b'S2REPORT'+kw['boot'].encode()+b'\n'+body,'sha256')
    log=''.join('BV2 L2 s2-%d=%s\n'%(i,body[i*32:i*32+32].hex()) for i in range(8))
    return log+'BV2 L2 s2-mac='+mac.hex()+'\n'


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
        for offset in range(224,256,4):
            reject(record,**(kw|dict(log=perturb(kw,offset))))
        print({k:v for k,v in row.items() if k not in ('post','boot')})
    a,b=rows
    join(a,b)
    reject(join,a,b|dict(boot=a['boot']))
    reject(join,a,b|dict(post=bytes(32)))
    reject(join,b,a)
    reject(join,a,b|dict(version=2))
    print('VM receipts and 36 rejection cases passed')


if __name__=='__main__':
    test(Path(sys.argv[1]))
