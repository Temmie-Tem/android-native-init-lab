"""Test-only, no phone carrier. Simulate a trusted debit and clock on QEMU's UART."""
import hashlib
import os
from pathlib import Path
import re
import socket
import subprocess as sp
import sys
import time

import server5

# Reuse the real signed primary and host-key verification code. Only the
# helper definitions are included, never the restart1/2 scenario dispatcher.
case,tag=sys.argv[1:]
base=Path(__file__).resolve().parents[1]/'restart_trials/vm.py'
source=base.read_bytes()
digest=hashlib.sha256(source).hexdigest()
expected='21f8f5ef3e39c0ca1c8a3f5dd490074f0971362f310e7e54fa6e5fc56f4255a8'
if digest!=expected:
    raise ValueError(f'check=restart_fixture value={digest} limit={expected}')
helpers=source.decode().split('with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp,')[0]
helpers=helpers.replace('server5.paths(name)',"server5.paths('solo1-h0')").replace('517*10**9','550*10**9')
sys.argv[1:]=['restart2','normal',tag]
exec(compile(helpers,str(base),'exec'))
require(name=='restart2' and out.name==tag and w.name=='solo1-h0','check=fixture value=unexpected limit=solo1-h0')
require(cmd[cmd.index('-serial')+1]=='stdio' and cmd[cmd.index('-m')+1]=='768','check=fixture value=unexpected limit=stdio+768MiB')
if case=='offline':
    cmd.append('-S')


def wait_n(token,count,timeout):
    cap=time.monotonic()+timeout
    while watch().count(token)<count:
        if time.monotonic()>=cap:
            raise TimeoutError(f'check=milestones value={console.read_bytes().count(token)} limit={count}')
        time.sleep(.05)


def offline():
    # Start with no carrier, before the first byte of guest code.
    for _ in range(100):
        if Path('qmp').is_socket(): break
        time.sleep(.05)
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(4)
        s.connect('qmp')
        with s.makefile('rb') as lines:
            require('QMP' in json.loads(lines.readline()),'QMP greeting')
            for op in [dict(execute='qmp_capabilities'),
                       dict(execute='set_link',arguments=dict(name='lan',up=False)),dict(execute='cont')]:
                s.sendall(json.dumps(op).encode()+b'\n')
                r=json.loads(lines.readline())
                while 'event' in r: r=json.loads(lines.readline())
                require('return' in r,'set carrier')


def fixture(start,elapsed):
    guest.stdin.write(f'MODEL {start} {elapsed}\n'.encode())
    guest.stdin.flush()


def local(ordinal):
    wait_n(b'check=local_ssh ',ordinal-1,50)
    rescue()
    # A separate guest operator login, never a renewal or second activation.
    import server1_pc as pc
    ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentityAgent=none',
         '-oIdentitiesOnly=yes','-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',
         f'-oUserKnownHostsFile={out}/known_hosts','-i',w/'vm-client',
         '-p',str(ports[2]),'lab@'+vm.LOCAL]
    pc.set_utc(ssh)
    app=sp.run(ssh+[pc.READY],capture_output=True,timeout=32)
    require(app.returncode==0,f'check=application_ready_rc value={app.returncode} limit=0')
    print('boot',ordinal,'pinned WLAN SSH, UTC and HoneyDispatch ready')


def elapsed():
    return (probe.clock()-began)//10**6


marker=b'SOLO read synthetic debit'
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp,console.open('xb',buffering=0) as log:
    udp.bind((vm.LOCAL,station.LAN_PORT))
    udp.settimeout(95)
    began=probe.clock()
    guest=sp.Popen(cmd,stdout=log,stderr=sp.STDOUT,stdin=sp.PIPE,cwd=out,
                   env=dict(LD_LIBRARY_PATH=str(w/'qemu/lib/x86_64-linux-gnu'),LANG='C',TMPDIR=str(out)))
    first=None
    try:
        if case=='offline':
            offline()
        elif case in ('ideal','lost'):
            first=permitted()
            # Silence after slot 60. No more commands to either station link.
            until(b'check=neutral_restart ',22)
            wait_n(marker,1,90)
            if case=='ideal':
                fixture(2,elapsed())
                local(2)
                until(b'check=withhold ',60)
                observed_feed=probe.clock()
                delay=reset_event()
                require(30000<delay<38000,f'check=model_reset_ms value={delay} limit=30000..38000')
                wait_n(marker,2,95)
                fixture(3,elapsed())
                local(3)
        elif case!='silent':
            wait_n(marker,1,80)
            fixture(*{'time':(2,-1),'limit':(4,230000),'expired':(3,500000)}[case])
        rc=guest.wait(timeout=255)
        require(rc==0,f'check=guest_rc value={rc} limit=0')
    finally:
        if guest.poll() is None:
            guest.kill()
            guest.wait(timeout=5)


def verify_console(text,case,wall_ms):
    def expect(name,actual,limit):
        if actual!=limit:
            raise ValueError(f'check={name} value={actual} limit={limit}')

    admitted=case in ('ideal','lost')
    boots=3 if case=='ideal' else 2 if admitted else 1
    tags=re.findall(r'TRIAL check=boot_tag value=(\d+)',text)
    expect('tags',len(tags),boots)
    expect('unique_tags',len(set(tags)),boots)
    expect('watchdog_arms',len(re.findall(r'VM armed .*starts=1 pings=0 stops=0',text)),boots)
    expect('download',text.count('VM intercepted RESTART2 download'),1)
    expect('stops',sum(map(int,re.findall(r'VM .* stops=(\d+)',text))),0)
    expect('primary',text.count('check=primary '),int(admitted))
    expect('neutral_restart',text.count('check=neutral_restart '),int(admitted))
    expect('local_ssh',text.count('check=local_ssh '),2 if case=='ideal' else 0)
    if case=='ideal':
        expect('withhold',text.count('check=withhold '),1)
        expect('debits',re.findall(r'check=synthetic_start value=(\d+)',text),['2','3'])
        expect('total_cutoff','total_ms' in text,True)
        if not 498000<=wall_ms<505000:
            raise ValueError(f'check=model_ms value={wall_ms} limit=[498000,505000)')
    elif case=='offline':
        expect('lease',text.count('check=station_step value=22'),0)
        expect('request',text.count('check=route_sent'),0)
    else:
        why={'silent':'debit_ready','lost':'debit_ready','time':'elapsed_min',
             'expired':'elapsed_ms','limit':'debit_max'}[case]
        expect(why,text.count('name='+why+' '),1)
    print('PASS',case,boots,'boots, one modeled Download, wall ms',wall_ms)


verify_console(console.read_text(errors='replace'),case,elapsed())
