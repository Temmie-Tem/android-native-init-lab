"""PC only, during an authorized server1 service. No discovery, retries or runner calls."""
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
        raise ValueError('server1 verification failed')


READY = """for n in $(busybox seq 1 50); do
    if test -S /run/hdapp/http.sock && test -f /run/hdapp/recorded &&
       ss -lnt | grep -qE ':18080[[:space:]]'; then exit 0; fi
    sleep .4
done
exit 1"""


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


def main(action):
    from server1 import MAIN, DEST, WORK
    from exercise import station, host_key
    from s22plus_native_records_v3 import read, verify
    src=MAIN/'workspace/private/outputs/s22plus-lean-images'
    v=read(src/'server1/delivery.json')
    check(v['ap']['sha256']==read(DEST/'delivery.json')['ap']['sha256'] and v['study']==station.ARMED_STUDY)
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
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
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
                return sp.check_output(ssh+[cmd],stdin=sp.DEVNULL,stderr=sp.DEVNULL,timeout=30)
            check(remote('id -u')==b'1000\n')
            if action=='start' and link=='usb':
                set_utc(ssh)
                remote(READY)
            if action in ('start','test'):
                agent='server1-'+link
                expected.append((agent,time.time()))
                get(host,18080,'/?server1='+link,source,agent)
            if action=='status':
                data=remote('systemctl status && journalctl --utc --no-pager -n 30')
                path=WORK/f'status-{time.time_ns()}.txt'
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
                path=WORK/f'export-{time.time_ns()}.tar'
                with path.open('xb') as f:
                    f.write(data)
                print('Private archive saved to',path)
                print(inspect(data,expected),'JSONL records and journal verified')
                return


if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=2 or sys.argv[1] not in ('start','test','export','status','honey','web'):
        raise SystemExit('Usage: server1_pc.py start|test|export|status|honey|web')
    try:
        main(sys.argv[1])
    except Exception as error:
        raise SystemExit(f'{type(error).__name__}: check the current server1 run and link. No automatic retry.')
