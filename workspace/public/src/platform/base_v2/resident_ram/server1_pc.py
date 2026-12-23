"""PC only, during an authorized server service. No discovery, retries or runner calls."""
from datetime import datetime
from http.client import HTTPConnection
from ipaddress import IPv4Interface, IPv4Address
import io
import json
import os
from pathlib import Path
import select
import subprocess as sp
import sys
import tarfile
import tempfile
import time


def check(condition):
    if not condition:
        raise ValueError('server verification failed')


READY = """for n in $(busybox seq 1 50); do
    if test -S /run/hdapp/http.sock && test -f /run/hdapp/recorded &&
       ss -lnt | grep -qE ':18080[[:space:]]'; then exit 0; fi
    sleep .4
done
exit 1"""

SERVERS = ('server1','server2','server3')
COMPARE = """set -eu
v=/sys/devices/server3/bandwidth
trap 'echo off > "$v"' EXIT
for step in off medium max off; do
    echo "$step" > "$v"
    sleep 1
    cat "$v"
    memlat 7
    cat "$v"
done"""
DRAM = 'cat /sys/devices/server3/dram'
MEASURE = {'memlat':'memlat', 'compare':COMPARE, 'dram':DRAM,
           'compare-dram':COMPARE.replace('cat "$v"', 'cat "$v"\n    '+DRAM)}


def set_utc(ssh):
    with sp.Popen(ssh+['labctl utc'], stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL) as proc:
        try:
            check(select.select([proc.stdout],[],[],12)[0] and proc.stdout.readline(6)==b'UTC?\n')
            proc.communicate(str(time.time_ns()).encode()+b'\n',timeout=16)
            check(proc.returncode==0)
        finally:
            if proc.poll() is None:
                proc.kill()


def get(host,port,path,source=None,agent='server1'):
    c=HTTPConnection(host,port,timeout=6,source_address=(source,0) if source else None)
    try:
        c.request('GET',path,headers={'User-Agent':agent})
        r=c.getresponse()
        check(r.status==200)
        return r.read(65536)
    finally:
        c.close()


def inspect(data, expected=()):
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:') as archive:
        rows=[]
        for member in archive:
            path=Path(member.name)
            check(member.isfile() and not path.is_absolute() and '..' not in path.parts)
            if member.name.endswith('.jsonl'):
                rows.extend(json.loads(line) for line in archive.extractfile(member))
        check(archive.getmember('journal.txt').size>0)
        for agent,start in expected:
            check(any(r['user_agent']==agent and r['status_code']==200 and r['method']=='GET'
                      and r['timestamp'].endswith('+00:00')
                      and abs(datetime.fromisoformat(r['timestamp']).timestamp()-start)<4 for r in rows))
        return len(rows)


def current(runs, binding):
    # Do not guess from directory mtimes. The signed hello binds this archive.
    from s22plus_native_records_v3 import clock, host_boot, read
    candidates=[]
    for trace in runs.glob('*/station'):
        if not (trace/'finished.json').is_file() or (trace/'shutdown.json').exists():
            continue
        row=read(trace/'consumed.json')
        owner=row['owner']
        if (not row['virtual'] and owner.get('host_boot')==host_boot()
                and row['at']<=clock()<row['at']+1800*10**9
                and bytes.fromhex(row['hello'])[8:40]==binding):
            candidates.append(trace.parent)
    check(len(candidates)==1)
    return candidates[0]


def main(action, name='server1'):
    check(name in SERVERS)
    from server1 import MAIN, DEST, WORK, base
    work = WORK if name=='server1' else WORK.with_name(name)
    base.WORK = work
    from exercise import station, host_key
    from s22plus_native_records_v3 import read, verify
    src=MAIN/'workspace/private/outputs/s22plus-lean-images'
    v=read(src/name/'delivery.json')
    check(v['ap']['sha256']==read(DEST.with_name(name)/'delivery.json')['ap']['sha256'] and v['study']==station.ARMED_STUDY)
    trace=current(MAIN/'workspace/private/runs/s22plus-lean',verify(v['binding']).read_bytes())/'station'
    owner=read(trace/'consumed.json')['owner']
    report=station.decode(trace,v,owner)
    check(report['send_accepted'] and len(report['events'])==27 and not (trace/'shutdown.json').exists())
    lan=IPv4Interface(v['lan_plan']['host'])
    peer=IPv4Address(read(verify(report['packet_received']))['source'])
    check(peer in lan.network and peer!=lan.ip)
    usb=v['network']
    key=verify(v['wifi_key']).read_bytes()
    client=src/'debian/lab-client'
    expected=[]
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        known=Path(tmp)/'hosts'
        for link,host,source in [('usb',usb['device_ip'],usb['host_ip']),('wifi',str(peer),str(lan.ip))]:
            public=host_key(get(host,8081,'/host',source),report['boot'],key)
            if not known.exists():
                known.write_bytes(b'ram '+public)
            check(known.read_bytes()==b'ram '+public)
            ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oHostKeyAlias=ram',
                 '-oStrictHostKeyChecking=yes','-oConnectTimeout=6',f'-oUserKnownHostsFile={known}',
                 '-i',str(client),'-p','2222','-b',source,'lab@'+host]
            def remote(cmd):
                timeout=360 if cmd in (COMPARE,MEASURE['compare-dram']) else 135 if cmd=='memlat' else 30
                return sp.check_output(ssh+[cmd],stdin=sp.DEVNULL,stderr=sp.DEVNULL,timeout=timeout)
            check(remote('id -u')==b'1000\n')
            if action=='start' and link=='usb':
                set_utc(ssh)
                remote(READY)
            if action in ('start','test'):
                agent=name+'-'+link
                expected.append((agent,time.time()))
                get(host,18080,'/?'+name+'='+link,source,agent)
            if action in MEASURE:
                data=remote(MEASURE[action])
                path=work/f'{action}-{time.time_ns()}.txt'
                with path.open('xb') as f:
                    f.write(data)
                print('Memory measurements saved to',path)
                if action.startswith('compare'):
                    rows=data.splitlines()
                    check([x.split()[0] for x in rows if x.startswith(b'mode=')]==
                          [b'mode='+s for s in (b'off',b'medium',b'max',b'off') for _ in range(2)])
                    check(sum(x.startswith(b'cpu=7 ') and x.endswith(b'verify=ok') for x in rows)==60)
                if action in ('dram','compare-dram'):
                    check(sum(x.startswith(b'model=0 mccc_period_ps=') and b' mccc_Hz=' in x
                              for x in data.splitlines())==(1 if action=='dram' else 8))
                return
            if action=='status':
                data=remote('systemctl status && journalctl --utc --no-pager -n 30')
                path=work/f'status-{time.time_ns()}.txt'
                with path.open('xb') as f:
                    f.write(data)
                print('Private service status and journal saved to',path)
                return
            if action in ('honey','web'):
                remote('labctl restart '+action)
                print('Restart queued for',action)
                return
            if action=='export' or link=='wifi':
                data=remote('labctl export')
                path=work/f'export-{time.time_ns()}.tar'
                with path.open('xb') as f:
                    f.write(data)
                print('Private archive saved to',path)
                print(inspect(data,expected),'JSONL records and journal verified')
                return


if __name__=='__main__':
    os.umask(0o077)
    args=sys.argv[1:]
    name=args.pop(0) if len(args)==2 else 'server1'
    actions=('start','test','export','status','honey','web')
    if name in ('server2','server3'):
        actions+=('memlat',)
    if name=='server3':
        actions+=('compare','dram','compare-dram')
    if name not in SERVERS or len(args)!=1 or args[0] not in actions:
        raise SystemExit('Usage: server1_pc.py [server1|server2|server3] start|test|export|status|honey|web|memlat|compare|dram|compare-dram')
    try:
        main(args[0],name)
    except Exception as error:
        raise SystemExit(f'{type(error).__name__}: check the current {name} run and link. No automatic retry.')
