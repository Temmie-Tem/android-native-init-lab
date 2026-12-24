"""Reuse the pinned Debian1 packer and fixtures. No connected operations."""
import fcntl
import os
from pathlib import Path
import sys

from render import base, c, d, once, r, trial

lock = Path('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock')
# C1 fixture cases read the F2FS census over the real client path.
C1_LOGIN = {p.name for p in (d/'fixtures').iterdir()} if d.name == 's20-c1' else set()
op = sys.argv[5]
dt, cfg = {
    1: ('6e60ef866ea81774ee16bf6bde0ee9c36c444c4a9c976dfa8c34fd06f9b50b4a',
        'b8614add70afd9e030686aeeb914e9fb38c4e5c56654c32b6d4cfd95e7a92e4f'),
    2: ('bc8e0bbe0be2974b1bd55cb4ccf29434452f97cb4dab71046be316eeb988623a',
        '8047f385e15daa6eb8c31992a1a799800af83f80f9a82881809568b8ffea1c3d'),
    4: ('49586a661d1f1463f8bd035e7424c89e6a80422ec5fd65d37d65d733298ea750',
        '8047f385e15daa6eb8c31992a1a799800af83f80f9a82881809568b8ffea1c3d'),
    8: ('c1b5e0de5446dbf1d10ee76b8fb7cc2df577d075950a6a45d6a319c60525c564',
        'c63d548c51c8e2b0cbb930a14b5638081ddd035caf332ae06a4bd0fa010ee04c'),
    7: ('49586a661d1f1463f8bd035e7424c89e6a80422ec5fd65d37d65d733298ea750',
        'c63d548c51c8e2b0cbb930a14b5638081ddd035caf332ae06a4bd0fa010ee04c'),
}[{3:2,5:4,6:4,9:8}.get(trial,trial)]


def execute(name, program):
    exec(compile(program, str(base/name), 'exec'), dict(__name__='__main__', __file__=str(base/name)))


if op == 'package':
    source = r.read(base/'package.py','190451a27c885bb687526c610555a6278a644e643b486d6d8b34f9d5184eaf06').decode()
    source = once(source,'cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4',dt)
    source = once(source,'b8614add70afd9e030686aeeb914e9fb38c4e5c56654c32b6d4cfd95e7a92e4f',cfg)
    execute('package.py',once(source,'debian1-h0',f'y2q-{d.name[4:]}-h0'))
elif op == 'loaders':
    source = r.read(base/'loaders.py','fce54de6518f54709bebc38f93115f09bab63aad8c2cc42b65ca7dcb738da962').decode()
    # Keep all comparisons on the selected CPU cases. Read the paused guest's
    # physical memory via the shared RAM file. Cross-check boundaries via GDB.
    adapter = (Path(__file__).parent/'ramfile.inc').read_text()
    source = once(source, "(d/'handoff.py').write_text(script)", adapter+"\n(d/'handoff.py').write_text(script)")
    source = once(source,'max_workers=5','max_workers=1')
    if trial >= 3:
        # Both endpoints for all six trees plus the full rejection corpus.
        source = once(source,"(d/'handoff.py').write_text(script)",
                      "script = script.replace('slot in range(64) for i', 'slot in (0,63) for i')\n(d/'handoff.py').write_text(script)")
        source = once(source,'for n in range(64):','for n in (0,63):')
    # ramfile.inc holds vm4.lock through every VM and GDB check.
    execute('loaders.py',source)
else:
    source = r.read(base/'fixture.py','dfedf2000b2c03e6bf661f63e0917491815ddb00368cbfe3393e6c2e00f938a9').decode()
    if trial >= 5:
        source = once(source, "login = case in ('lan','absent','unit','wifi-fail')", "login = case in ('lan','absent','unit','wifi-fail','no-acm')"+(" or case in "+repr(sorted(C1_LOGIN)) if d.name=='s20-c1' else ''))
    if trial >= 2:
        source = once(source, 'with endpoint(),', (Path(__file__).parent/(f'pci{min(7,trial)}.inc' if trial>=6 else 'pci.inc')).read_text()+'\nwith endpoint(),')
        if op=='absent' and trial<5:
            token = 'read'
            command = (f"status; printf {token} > /sys/kernel/y2q_read_once || exit 1; "
                       f"if printf {token} > /sys/kernel/y2q_read_once 2>/dev/null; then exit 2; fi; "
                       "i=0; while [ $i -lt 50 ]; do i=$((i+1)); grep -q worker= /sys/kernel/y2q_ufs && break; sleep 1; done; "
                       "cat /sys/kernel/y2q_ufs; grep -q stopped=1 /sys/kernel/y2q_ufs")
            if trial >= 3:
                command += (f" && klog 2000 | grep -F \"Y2Q_UFS U{trial} worker=0\" && "
                            "if klog 2001 >/dev/null 2>&1; then exit 3; fi")
            source=once(source,"cwd=o,timeout=24,check=True","cwd=o,timeout=68,check=True")
            source=once(source, "echo protected; status'", "echo protected; "+command+"'")
    elif op=='absent':
        source=once(source,"cwd=o,timeout=24,check=True","cwd=o,timeout=68,check=True")
        source=once(source,"echo protected; status'", "echo protected; sleep 14; echo waiting; sleep 14; status; grep -q worker=0 /sys/kernel/y2q_ufs'")
    if trial >= 5 and (op in ('absent','no-acm') or (d.name == 's20-c1' and op in C1_LOGIN)):
        # The real operator path in the only SSH session this peer allows:
        # The client echoes each numbered stage line. A second arm is refused.
        client = (d/('c1-client.py' if d.name=='s20-c1' else f'u{trial}-client.py') if trial>=6 else Path(__file__).parent/'u5-client.py').resolve().as_posix()
        source = once(source, "        sp.run(['ssh','-F','/dev/null'", "        (lambda *a,**k:0)(['ssh','-F','/dev/null'")
        source = once(source, "cwd=o,timeout=24,check=True)", """cwd=o,timeout=24,check=True)
        wrapper=o/'connect.sh'
        wrapper.write_text('#!/bin/sh\\nshift\\nexec ssh -q -F /dev/null -T -o ProxyCommand="nc -U ch1" -o HostKeyAlias=y2q-ram '
                           '-o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o UserKnownHostsFile='+str(d/'keys/known_hosts')+
                           ' -o GlobalKnownHostsFile=/dev/null -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes '
                           '-o PreferredAuthentications=publickey -o ConnectTimeout=12 -i '+str(d/'keys/client')+' lab@y2q-ram "$@"\\n')
        wrapper.chmod(0o700)
        tail=('; u5-read; echo U5_READ_RC=$?; if printf arm5 > /sys/kernel/y2q_read_once 2>/dev/null; then echo SECOND_ARM_ACCEPTED; exit 2; fi; '
              'echo second-arm-refused; cat /sys/kernel/y2q_ufs; cat /sys/kernel/y2q_replies 2>/dev/null; klog 2000')
        sp.run(['python3','CLIENT','--raw','--ssh',str(wrapper),'--cmd',script+tail],stdin=sp.DEVNULL,stdout=out,stderr=err,
               cwd=o,timeout=120,check=(CASE!='no-acm'))""".replace('CLIENT',client).replace('CASE',repr(op)))
    if trial >= 6:
        source=source.replace('u5-read',f'u{trial}-read').replace('U5_READ',f'U{trial}_READ').replace('printf arm5',f'printf arm{trial}')
        if d.name == 's20-c1':
            source=source.replace('u7-read','c1-read').replace('U7_READ','C1_READ')
    if trial >= 7 and d.name != 's20-c1' and op not in ("absent","no-acm"):
        source=once(source,"rd = c/'initrd.gz'",f"add('usr/bin/u{trial}-observe',(d/'tmp/u{trial}-test').read_bytes())\nrd = c/'initrd.gz'")
    if trial==9:
        # The real SSH case includes a minute of sustained reading.
        source = once(source,"'4','105',*virt.qemu()", "'4','230',*virt.qemu()")
        if op in ('absent','no-acm'):
            source = once(source,'cwd=o,timeout=120','cwd=o,timeout=215')
            source = once(source,"exec ssh -q -F","exec ssh -o ServerAliveInterval=10 -q -F")
    cases=sys.argv[5:]
    if len(cases)>1:
        # Amortize lock contention on short offline negative cases only.
        import check9
        assert trial==9 and len(cases)==len(set(cases))<=4
        assert set(cases)<=check9.focus()-check9.success-{'no-acm','radio'}
    with lock.open('rb') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX)
        for case in cases:
            sys.argv[5:]=[case]
            execute('fixture.py',source)
