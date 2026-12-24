"""PC operator client. Never launch the runner or infer a peer by discovery."""
from contextlib import contextmanager
import hmac
from ipaddress import IPv4Interface, IPv4Address
import os
from pathlib import Path
import re
import select
import subprocess as sp
import sys
import tempfile
import time

import server1_pc as pc
from server5 import HERE, HOST, PRIVATE, first
from server5_history import rows
from server5_keys import TAG, parse, enroll
from s22plus_native_records_v3 import read, verify

MAIN=first.MAIN/'workspace/private'
HONEY=first.MAIN.with_name('android-native-init-lab-honey')/'workspace/private'
IMAGES=MAIN/'outputs/s22plus-lean-images'
RUNS=MAIN/'runs/s22plus-lean'
INTACT={'server5-73k-30':(1800,'BV2-ARMED-FINISH-30M'), 'server5-73k':(21600,'BV2-SERVER5-6H')}
KERNEL73=('server5-73','server5-73m',*INTACT)
HONEY_PROFILES=('server5',*KERNEL73)


def update(ssh,secret,op,public):
    if op not in ('add','remove') or not public.strip() or public.count(b'\n')!=1:
        raise ValueError('expected one key')
    with sp.Popen(ssh+['python3 -IB /server5_keys.py relay'],stdin=sp.PIPE,stdout=sp.PIPE,
                  stderr=sp.DEVNULL) as proc:
        try:
            pc.check(select.select([proc.stdout],[],[],12)[0])
            nonce=bytes.fromhex(proc.stdout.readline(66).decode())
            pc.check(len(nonce)==32)
            data=enroll(hmac.digest(secret,TAG,'sha256'),nonce,op,public)
            result,_=proc.communicate(data,timeout=14)
            pc.check(proc.returncode==0 and result==b'updated\n')
        finally:
            if proc.poll() is None:
                proc.kill()


def fingerprint(host=HOST):
    info=sp.check_output(['ssh-keygen','-E','sha256','-lf',host.with_suffix('.pub')],text=True)
    print('S22+ host',info.split()[1])


@contextmanager
def connect(name,link):
    private=HONEY if name in HONEY_PROFILES else PRIVATE
    work=private/'scratch'/name
    first.base.WORK=work
    from exercise import station, host_key
    value=read(IMAGES/name/'delivery.json')
    seconds=value['duration']
    pc.check(value['ap']['sha256']==read(private/'outputs'/name/'delivery.json')['ap']['sha256'])
    if name in INTACT:
        actual=(seconds,value['study'])
        if actual!=INTACT[name]:
            raise ValueError(f"check=client_study value={actual} limit={INTACT[name]}")
    else:
        pc.check(seconds in range(3600,43201,3600) and value['study']==f'BV2-SERVER5-{seconds//3600}H')
    trace=pc.current(RUNS,verify(value['binding']).read_bytes(),duration=seconds)/'station'
    report=station.decode(trace,value,read(trace/'consumed.json')['owner'])
    pc.check(report['send_accepted'] and len(report['events'])==27 and not (trace/'shutdown.json').exists())
    lan=IPv4Interface(value['lan_plan']['host'])
    peer=IPv4Address(read(verify(report['packet_received']))['source'])
    pc.check(peer in lan.network and peer!=lan.ip)
    host,source=((value['network']['device_ip'],value['network']['host_ip'])
                 if link=='usb' else (str(peer),str(lan.ip)))
    secret=verify(value['wifi_key']).read_bytes()
    def proof():
        # A persistent host key by itself cannot distinguish two RAM boots.
        # A scheduled pull must still belong to the original station run.
        active=pc.current(RUNS,verify(value['binding']).read_bytes(),duration=seconds)
        pc.check(active/'station'==trace)
        public=host_key(pc.get(host,8081,'/host',source),report['boot'],secret)
        pc.check(public==(private/'keys-server/s22.pub').read_bytes())
        return public

    public=proof()
    with tempfile.TemporaryDirectory(dir=work) as folder:
        known=Path(folder)/'known_hosts'
        known.write_bytes(b'ram '+public)
        ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none',
             '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes','-oConnectTimeout=6',
             '-oServerAliveInterval=15','-oServerAliveCountMax=2',f'-oUserKnownHostsFile={known}',
             '-i',str(IMAGES/'debian/lab-client'),'-b',source,'-p','2222','lab@'+host]
        yield ssh,secret,work,peer,seconds,proof


def schedule(seconds,elapsed):
    # Start each snapshot a minute before the half hour, including the last.
    return [s-60 for s in range(1800,seconds+1,1800) if s-60>elapsed]


def watch(ssh,work,seconds,once,proof,*,observer=False,memory=False):
    def remote(cmd,timeout=35):
        return sp.check_output(ssh+[cmd],stdin=sp.DEVNULL,timeout=timeout)
    if not once and not observer and remote('if test -s /run/server1.utc; then echo ready; fi')!=b'ready\n':
        pc.set_utc(ssh)
    remote(pc.READY)
    def export():
        data=remote('labctl export',75)
        pc.inspect(data)
        path=work/f'export-{time.time_ns()}.tar'
        with path.open('xb') as out:
            out.write(data)
        print('Export saved',path,flush=True)
    if once:
        export()
        return
    start=time.monotonic()
    stamp,history=remote('head -1 /proc/uptime; cat /server5-health').split(b'\n',1)
    sample=rows(history)[-1]
    elapsed=seconds-sample['remaining_s']+float(stamp.split()[0])-sample['uptime_s']
    pc.check(0<=elapsed<seconds)
    print('UTC ready, exporting every half hour',flush=True)
    export()
    exports=schedule(seconds,elapsed)
    pulls=set()
    if memory:
        pulls.update(range((int(elapsed)//300+1)*300,seconds,300))
        pulls.add(elapsed)
        log=work/f'memory-{time.time_ns()}.txt'
    for due in sorted(set(exports)|pulls):
        time.sleep(max(0,start+due-elapsed-time.monotonic()))
        proof()
        if due in exports:
            export()
        if due in pulls:
            try:
                sample=remote('s22-health memory',12)
                with log.open('ab') as out:
                    out.write(sample)
            except (OSError,sp.SubprocessError):
                print('Memory snapshot unavailable at',int(due),flush=True)


def repack(name):
    if name=='server5' or (PRIVATE/'outputs'/name).exists() or (PRIVATE/'scratch'/name).exists():
        raise ValueError('choose a fresh server5-suffix')
    # Use the same Image, board checks and fresh station binding. No flash or import.
    folder=PRIVATE/'scratch'/name
    folder.mkdir(mode=0o700)
    for phase in ('prepare','board','loader','entry','pack'):
        cmd=([HERE/'server5_vm.sh','loader'] if phase=='entry' else
             [sys.executable,'-B',HERE/'server5.py',phase,'--name',name])
        with (folder/(phase+'.log')).open('xb') as log:
            sp.run(cmd,env=dict(os.environ,SERVER5_NAME=name),cwd=PRIVATE.parents[1],
                   check=True,stdout=log,stderr=sp.STDOUT,timeout=2700 if phase=='entry' else 900)
        print(phase,'PASS',flush=True)
    print(PRIVATE/'outputs'/name)


def main(argv=None,profile=None):
    os.umask(0o077)
    args=sys.argv[1:] if argv is None else list(argv)
    name=profile or os.environ.get('SERVER5_NAME','server5')
    if args in (['-h'],['--help']):
        print('s22 [usb|wifi] [command ...] | show | fingerprint | watch | export | add/remove public-file'
              + ('' if name in KERNEL73 else ' | repack server5-suffix'))
        return
    host=HONEY/'keys-server/s22' if name in HONEY_PROFILES else HOST
    if len(args)==2 and args[0]=='repack':
        if name in KERNEL73 or args[1] in KERNEL73:
            raise ValueError('check=repack_kernel value=7.3.11 limit=7.2.11 (use server573.py)')
        name=args[1]
    if name not in INTACT and not re.fullmatch(r'server5(?:-[a-z0-9]+)?',name):
        raise SystemExit('invalid image name')
    if args==['fingerprint']:
        return fingerprint(host)
    if args and args[0]=='repack':
        pc.check(len(args)==2)
        return repack(name)
    link=args.pop(0) if args and args[0] in ('usb','wifi') else ('wifi' if profile else 'usb')
    with connect(name,link) as (ssh,secret,work,peer,seconds,proof):
        if args==['show']:
            # Private terminal only. Ensure the station address is still assigned.
            addrs=sp.check_output(ssh+['ip -o -4 addr show dev wlan0'],timeout=12,text=True)
            pc.check(any(v.startswith(str(peer)+'/') for v in addrs.split()))
            fingerprint(host)
            print(f'ssh -p 2222 lab@{peer}')
        elif args and args[0] in ('add','remove'):
            pc.check(len(args)==2)
            update(ssh,secret,args[0],parse(Path(args[1]).read_bytes()))
            print('RAM operator key list updated')
        elif args==['watch'] and name in ('server5-73m',*INTACT):
            watch(ssh,work,seconds,False,proof,memory=True)
        elif args in (['watch'],['export']):
            watch(ssh,work,seconds,args==['export'],proof)
        else:
            raise SystemExit(sp.call(ssh+args))
