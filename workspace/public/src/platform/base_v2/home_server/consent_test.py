"""H0. No live station, session lookup or network. Exercise both endpoints."""
import contextlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
import select
from unittest.mock import patch
from uuid import uuid4

import client
import lease
import permit
from profiles import MODEL, STORAGE, lease_policy

sys.path[:0]=[str(client.HERE.parent/'resident_ram'),str(client.HERE.parents[2]/'scripts/revalidation'),
              str(client.HERE.parents[2])]
import s22plus_lean as lean
import server5_keys
from server5_keys import enroll


def refuses(fn,*args):
    try:fn(*args)
    except ValueError:return
    raise AssertionError('accepted invalid authorization')


def trial(work):
    now=9000
    floor=2_000_000_000
    end=floor+4000
    boot=str(uuid4())
    task=dict(ap=dict(sha256='1'*64),scope='fixture',target='fixture',storage=STORAGE)
    grant=dict(device='unit',scope='fixture',target='fixture',end_unix=end,attendance='mixed',
               storage=dict(**STORAGE,away=False,end_unix=end))
    begin=dict(target='fixture',candidate_ap=task['ap'],attendance='attended')
    run=work/'runs/s22plus-lean/mock'
    run.mkdir(parents=True)
    session=work/'consent'
    session.write_text(json.dumps(grant))
    session.chmod(0o600)
    (run/'task.json').write_text(json.dumps(task))
    (run/'download.json').write_text(json.dumps(begin))
    owner=lambda:lease.Authority(run,boot,lean.read,'unit')
    with patch.object(lease,'SESSION',session),patch.object(lease,'PRIVATE',work), \
         patch.object(lease,'ms',side_effect=lambda:now),patch.object(lease.time,'time',return_value=floor) as clock:
        lean._storage(task,grant,'attended')
        refuses(lean._storage,task,grant,'unattended')
        refuses(lease.eligible,task,grant,dict(begin,attendance='unattended'),'unit',floor)
        for change in (dict(away=True),dict(end_unix=floor),dict(end_unix=end+1),dict(scope='other'),
                       dict(blocks=True),dict(flushes=0),dict(blocks=MODEL.blocks+1),dict(flushes=MODEL.flushes-1)):
            altered=grant|{'storage':grant['storage']|change}
            refuses(lease.eligible,task,altered,begin,'unit',floor)
        active=owner()
        assert active.remaining()==4000000
        now+=5000
        clock.return_value=floor-10000
        assert active.remaining()==3995000
        clock.return_value=end
        assert active.remaining()==0
        clock.return_value=floor
        assert active.remaining()==0
        for alternate in (grant|dict(storage=None),grant|dict(scope='other'),grant|dict(end_unix=end+1),{}):
            active=owner()
            assert active.remaining()>0
            session.write_text(json.dumps(alternate))
            assert active.message(bytes(32))[0]=='withdraw'
            session.write_text(json.dumps(grant))
            assert active.remaining()==0
        active=owner()
        (run/'result.json').write_text('{}')
        assert active.remaining()==0
        (run/'result.json').unlink()
        active=owner()
        links=[]
        @contextlib.contextmanager
        def synthetic(profile,link,**kw):
            assert profile==MODEL.loader and kw['lease'] and kw['home_server']
            links.append(link)
            if link=='usb':raise TimeoutError()
            yield link
        with patch.object(lease,'transfer',return_value='permit'):
            assert lease.renew(active,synthetic)=='permit' and links==['usb','wifi']
        with patch.object(lease,'transfer',side_effect=TimeoutError):
            assert lease.renew(active,synthetic) is None and links==['usb','wifi']*2
        secret=os.urandom(32)
        identity=work/'boot'
        identity.write_text(boot+'\n')
        window=work/'gate'
        def send(nonce,op,payload,mac=None):
            frame=mac or enroll(secret,nonce,op,payload)
            permit.receive(op.encode(),payload,frame,nonce,secret,enroll,lease_policy(),work,identity,window)
        with patch.object(permit,'uptime_ms',side_effect=lambda:now):
            nonce=permit.challenge()
            op,msg=active.message(nonce)
            assert op=='permit'
            for k,val in [(0,str(uuid4())),(1,now+1),(2,now+180001),(3,MODEL.blocks+1),
                          (4,MODEL.flushes+1),(5,'0'*64)]:
                bits=msg.decode().split()
                bits[k]=str(val)
                refuses(send,nonce,op,(' '.join(bits)+'\n').encode())
            refuses(send,permit.challenge(),op,msg,enroll(secret,nonce,op,msg))
            now-=1
            refuses(send,nonce,op,msg)
            now+=1
            send(nonce,op,msg)
            refuses(send,nonce,op,msg)
            current=work/'permit'
            assert current.read_bytes()==msg
            now+=45000
            nonce=permit.challenge()
            send(nonce,*active.message(nonce))
            saved=current.read_bytes()
            assert int(saved.split()[2])==now+180000
            now+=145000
            nonce=permit.challenge()
            refuses(send,nonce,*active.message(nonce))
            assert current.read_bytes()==saved
            session.unlink()
            send(nonce,*active.message(nonce))
            assert (work/'withdrawn').exists() and window.read_text()=='withdraw'
            assert active.revoked
            refuses(send,nonce,op,msg)
            assert current.read_bytes()==saved
        # The phone's independent deadline is never a function of UTC.
        with patch.object(permit.time,'clock_gettime_ns',return_value=17000000) as get:
            for x in (0,floor,end*2):
                clock.return_value=x
                assert permit.uptime_ms()==17
                get.assert_called_with(permit.time.CLOCK_BOOTTIME)
    print('H0 lease: attended scope, dual paths, changed/expired/lost consent, result, '
          'MAC, boot, caps, future, stale, replay, revocation and clock steps PASS')


def run_pc(folder):
    # No device commands. The process under test is the actual renewal
    # loop with a local stdio endpoint standing in for authenticated SSH.
    lease.PRIVATE=folder
    lease.SESSION=folder/'consent'
    run=folder/'runs/s22plus-lean/mock'
    boot=(folder/'boot').read_text().strip()
    active=lease.Authority(run,boot,lean.read,'unit')
    @contextlib.contextmanager
    def offline(profile,link,**kw):
        assert link=='usb'
        shim=[sys.executable,'-B',__file__,'peer',str(folder)]
        yield server5_keys,shim,None,None,None,None,None,lambda:True,bytes(32),run,boot
    lease.maintain(active,offline)


def peer(folder):
    import hmac
    challenge=permit.challenge()
    print(challenge.hex(),flush=True)
    line=sys.stdin.buffer.readline(4600)
    _,op,body=line.split(b' ',2)
    key=hmac.digest(bytes(32),server5_keys.TAG,'sha256')
    permit.receive(op,body,line,challenge,key,enroll,lease_policy(),folder,folder/'boot',folder/'window')
    print('updated',flush=True)


def transport(work):
    session=work/'consent'
    end=int(time.time())+1000
    source=json.dumps(dict(device='unit',scope='fixture',target='fixture',end_unix=end,
                  attendance='attended',storage=dict(**STORAGE,away=False,end_unix=end)))
    for event in ('killed','changed','removed'):
        case=work/event
        case.mkdir()
        (case/'boot').write_text(str(uuid4()))
        run=case/'runs/s22plus-lean/mock'
        run.mkdir(parents=True)
        for f in ('task.json','download.json'):
            (run/f).write_bytes((work/'runs/s22plus-lean/mock'/f).read_bytes())
        session=case/'consent'
        session.write_text(source)
        session.chmod(0o600)
        with sp.Popen([sys.executable,'-B',__file__,'pc',str(case)],stdout=sp.PIPE) as pc:
            def expect(op):
                assert select.select([pc.stdout],[],[],10)[0] and pc.stdout.readline().strip()==op
            try:
                expect(b'permit')
                sent=(case/'permit').read_bytes()
                assert session.read_text()==source
                if event=='killed':
                    pc.kill()
                    assert pc.wait(timeout=5)<0
                    with patch.object(permit,'uptime_ms',return_value=int(sent.split()[2])):
                        nonce=permit.challenge()
                        fields=sent.split()
                        now=permit.uptime_ms()
                        fields[1:3]=[str(now).encode(),str(now+180000).encode()]
                        msg=b' '.join(fields)+b'\n'
                        refuses(permit.receive,b'permit',msg,enroll(bytes(32),nonce,'permit',msg),
                                nonce,bytes(32),enroll,lease_policy(),case,case/'boot',case/'window')
                else:
                    if event=='removed':session.unlink()
                    else:session.write_text(json.dumps(json.loads(source)|dict(checked_runs=[])))
                    expect(b'withdraw')
                    assert pc.wait(timeout=5)==0 and (case/'window').read_text()=='withdraw'
                assert sent==(case/'permit').read_bytes()
            finally:
                if pc.poll() is None:pc.kill()
    print('PC loop and local authenticated relay, killed, changed and removed consent PASS')


def check():
    with tempfile.TemporaryDirectory() as t:
        trial(Path(t))
        transport(Path(t))


if __name__=='__main__':
    if len(sys.argv)==1:check()
    elif sys.argv[1]=='pc':run_pc(Path(sys.argv[2]))
    elif sys.argv[1]=='peer':peer(Path(sys.argv[2]))
    else:raise SystemExit(2)
