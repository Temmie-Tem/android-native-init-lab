"""S20+ adapter for server5_pc. Only use within an active attended run."""
import hmac
import io
import json
import os
from pathlib import Path
import re
import select
import subprocess as sp
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor

from server5_history import rows
from server5_keys import parse, TAG, enroll

work=Path(__file__).resolve().parent
HOST=work/'keys/host.openssh'


def check(ok):
    if not ok:
        raise ValueError('server check failed')


def update(ssh,secret,op,public):
    if op not in ('add','remove') or not public.strip() or public.count(b'\n')!=1:
        raise ValueError('expected one key')
    with sp.Popen(ssh+['python3 -IB /server5_keys.py relay'],stdin=sp.PIPE,stdout=sp.PIPE,
                  stderr=sp.DEVNULL) as proc:
        try:
            check(select.select([proc.stdout],[],[],12)[0])
            nonce=bytes.fromhex(proc.stdout.readline(66).decode())
            check(len(nonce)==32)
            data=enroll(hmac.digest(secret,TAG,'sha256'),nonce,op,public)
            result,_=proc.communicate(data,timeout=14)
            check(proc.returncode==0 and result==b'updated\n')
        finally:
            if proc.poll() is None:
                proc.kill()


def fingerprint():
    info=sp.check_output(['ssh-keygen','-E','sha256','-lf',HOST.parent/(HOST.name+'.pub')],text=True)
    print('S20+ host',info.split()[1])


def schedule(seconds,elapsed):
    # Start each snapshot a minute before the half hour, including the last.
    return [s-60 for s in range(1800,seconds+1,1800) if s-60>elapsed]


def inspect(data):
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:') as tar:
        item,=tar.getmembers()
        check(item.isfile() and item.name=='server5-health' and 0<item.size<=361*448)
        raw=tar.extractfile(item).read()
    samples=rows(raw)
    check(len(samples)*448==len(raw) and samples)
    return samples[-1]


def bundle(data, status, events):
    # Keep a fixed file list. No archive member is extracted on the host.
    sample=inspect(data)
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:') as tar:
        history=tar.extractfile('server5-health').read()
    records=b''.join(json.dumps(row,sort_keys=True).encode()+b'\n' for row in rows(history))
    check(len(status)<=65536 and len(events)<=131072)
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w') as tar:
        for name,payload in [('server5-health',history),('health.jsonl',records),
                             ('status.txt',status),('kernel.log',events)]:
            item=tarfile.TarInfo(name)
            item.mode=0o600
            item.size=len(payload)
            tar.addfile(item,io.BytesIO(payload))
    return buf.getvalue(),sample


def diagnose(state):
    # Only exported, bounded policy fields. A later status can differ from
    # the sample that refused the pulse, so the kernel event is authoritative.
    limits=dict(admitted='1',confirmed='1',adc_valid='1',battery_mC='10000..40000',
                cooling_level='0..4 after admission',cooling_s='<60',pulse_age_ms='<30000',
                mode='verified-off',status='mask-10-clear',soc256='1..25625',
                uv='3100000..<4350000',power_block='none',extension='allowed-if-admitted')
    for key,limit in limits.items():
        part=state.split(b'gauge_read=',1)[-1].split(b'\n',1)[0] if key=='status' else state
        match=re.search(rb'\b'+key.encode()+rb'=([A-Za-z0-9-]{1,40})\b',part)
        if match:
            print(f'check={key} value={match[1].decode()} limit={limit}',file=sys.stderr)


def watch(ssh,seconds,once):
    # Bind scheduled operations to this RAM boot. Never attest to darkness,
    # admit, attach a link, or renew a stay on another boot.
    read='cat /proc/sys/kernel/random/boot_id'
    boot=sp.check_output(ssh+[read],timeout=12).decode().strip()
    check(re.fullmatch('[0-9a-f-]{36}',boot))
    guard=f'test "$({read})" = {boot} && '
    def remote(cmd,timeout=12):
        return sp.check_output(ssh+[guard+'{ '+cmd+'; }'],stdin=sp.DEVNULL,timeout=timeout)
    def export():
        data=remote('labctl export',35)
        data,sample=bundle(data,remote('status'),remote("klog 400 | grep Y2Q || true"))
        path=work/f'export-{time.time_ns()}.tar'
        with path.open('xb') as out:
            out.write(data)
        print('Saved',path.name,'minute',sample['minute'],flush=True)
    if once:
        export()
        return
    start=time.monotonic()
    stamp,state=remote('head -1 /proc/uptime; panel status').split(b'\n',1)
    elapsed=float(stamp.split()[0])
    if not (0<=elapsed<seconds and b'confirmed=1 admitted=1' in state
            and f'end_s={seconds} '.encode() in state):
        diagnose(state)
        raise SystemExit(f'check=admission uptime={elapsed} limit={seconds} confirmed=1 admitted=1 required')
    due=[elapsed]+schedule(seconds,elapsed)
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending=None
        next_beat=elapsed
        while next_beat<seconds:
            time.sleep(max(0,start+next_beat-elapsed-time.monotonic()))
            try:
                remote('heartbeat',8)
            except (sp.SubprocessError,OSError):
                print('Pulse failed or refused. Check panel status. Gap limit 30 s.',file=sys.stderr,flush=True)
                # Stop once the pinned boot is gone. Do not attach a new run.
                if time.monotonic()-start+elapsed>=seconds-10:
                    break
                try:
                    diagnose(remote('cat /sys/kernel/y2q_status /sys/kernel/y2q_panel',6))
                except (sp.SubprocessError,OSError):
                    raise SystemExit('Pinned connection lost')
            if pending and pending.done():
                if pending.exception():
                    print('Export failed, keeping pulse schedule',file=sys.stderr,flush=True)
                pending=None
            if due and next_beat>=due[0] and not pending:
                due.pop(0)
                pending=worker.submit(export)
            next_beat=max(next_beat+10,time.monotonic()-start+elapsed)
        if pending:
            pending.result()


def repack(name):
    # Offline, fresh identity. Only the immutable kernel and base inputs
    # are reusable. Re-run the loader on the new board and archive.
    check(re.fullmatch('server5-[a-z0-9]+',name))
    source=work.parents[2]/'public/src/mainline/s20plus_y2q_h0/server'
    donor=Path(os.environ['S20_TOOLS']).resolve(strict=True)
    out=work.parent/('s20plus-y2q-'+name)
    out.mkdir(mode=0o700)
    (out/'input').symlink_to((work/'input').resolve(strict=True))
    def run(log,script,*args):
        with (out/log).open('xb') as stream:
            sp.run([sys.executable,'-B',source/script,out,*args],
                   stdout=stream,stderr=sp.STDOUT,check=True)
    run('share.log','build_server.py','share',work)
    run('root.log','build_server.py','root',donor,(work/'duration').read_text().strip())
    run('package.log','build_server.py','package')
    run('static.log','tests/audit.py','static')
    for part in range(5):
        run(f'board-{part}.log','../base_v1/tests/slots.py',str(part))
    run('audit.log','tests/audit.py')
    print(out)


def main():
    os.umask(0o077)
    args=sys.argv[1:]
    if args in (['-h'],['--help']):
        print('s20 [usb|wifi] [command ...] | show | fingerprint | watch | export | add/remove public-file | repack server5-suffix')
        return
    if len(args)==2 and args[0]=='repack':
        return repack(args[1])
    if args==['fingerprint']:
        return fingerprint()
    link=args.pop(0) if args and args[0] in ('usb','wifi') else 'usb'
    ssh=[str(work/'connect.sh'),'ssh' if link=='usb' else 'wlan-ssh']
    if args==['show']:
        reply=sp.check_output(ssh+['ip -4 addr show dev wlan0'],timeout=14)
        peer,=re.findall(rb'\binet ([0-9.]+)/24\b',reply)
        fingerprint()
        print('ssh -p 2222 operator@'+peer.decode())
    elif args and args[0] in ('add','remove'):
        check(len(args)==2)
        update(ssh,(work/'keys/enrollment').read_bytes(),args[0],parse(Path(args[1]).read_bytes()))
        print('RAM operator key list updated')
    elif args in (['watch'],['export']):
        watch(ssh,int((work/'duration').read_text()),args==['export'])
    else:
        raise SystemExit(sp.call(ssh+args))


if __name__=='__main__':
    main()
