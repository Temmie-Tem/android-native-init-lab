"""Additional isolated VM checks, using the original real-time armed observer."""
import io
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
import subprocess as sp
import sys
import tarfile
import time
from server1 import WORK, require
import exercise as vm
import server1_pc as pc

original_services = vm.services
original_command = vm.command
ports_extra = []


def command(src, trace, ports):
    ports_extra.extend(vm.lab.listen_port() for _ in range(2))
    cmd,network,address=original_command(src, trace, ports + ports_extra)
    # Preserve all eight virtual CPUs, the board clock rates and real-time
    # observation. Use multi-threaded TCG and a larger translation cache.
    cmd += ['-accel','tcg,thread=multi,tb-size=512']
    return cmd,network,address


def services(folder, ports, boot, key, due):
    original_services(folder, ports, boot, key, due)
    # On an ordinary boot mirror the PC's two GETs and one combined tar.
    expected=[]
    for link, ssh, honey in [('usb',ports[5],ports_extra[0]),('wifi',ports[2],ports_extra[1])]:
        def remote(cmd):
            cmds = ['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes',
                '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={folder}/known_hosts',
                '-i',WORK/'vm-client','-p',str(ssh),'lab@'+vm.LOCAL]
            if cmd=='utc':
                try:
                    return pc.set_utc(cmds)
                except Exception:
                    remote('journalctl --no-pager -n 50; ls -l /run/server1*; true')
                    raise
            proc=sp.run(cmds+[cmd],capture_output=True,timeout=26)
            with (folder/'ssh.log').open('ab') as log:
                log.write(proc.stderr)
                if cmd != 'labctl export':
                    log.write(proc.stdout)
            require(proc.returncode==0,'remote check '+cmd[:30])
            return proc.stdout
        if due == 0 and link == 'usb':
            if mode!='normal':
                remote('id; journalctl --no-pager -n 15')
            remote('utc')
            remote(pc.READY)
            if mode!='normal':
                remote('systemctl status && journalctl --no-pager -n 10')
        if mode=='stress' and link=='usb':
            limits=remote('''set -e
for u in honey.slice/honey-app honey.slice/honey-proxy system.slice/resident-http system.slice/resident-ssh; do
  d=/sys/fs/cgroup/$u.service
  echo "$u"; cat "$d"/memory.max "$d"/cpuset.cpus.effective
done
ps -e >/dev/null; top -bn1 >/dev/null; ss -lnt >/dev/null; ip link >/dev/null
python3 -IB -c "import sqlite3; print(sqlite3.sqlite_version)"
journalctl --no-pager -n 2
''')
            for unit,mib,cpu in (('honey-app',160,1),('honey-proxy',48,2),('resident-http',64,2),('resident-ssh',256,3)):
                require(f'/{unit}\n{mib<<20}\n{cpu}\n'.encode() in limits,'cgroup setting')
            remote('touch /home/lab/trigger')
            for i in range(50):
                if 'AFTER_OOM' in (folder/'console.log').read_text(errors='replace'):
                    break
                time.sleep(1)
            else:
                raise ValueError('OOM recovery timeout')
            negative = remote("""python3 -IB - <<'GUEST'
import errno,socket,os
assert os.getuid()==1000 and not os.access('/var/lib/hdlogs/data/logs',os.R_OK)
with socket.socket() as s:
    s.settimeout(1)
    assert s.connect_ex(('localhost',18080)) in (errno.EAGAIN,errno.ETIMEDOUT)
print('local denied')
GUEST""")
            require(negative==b'local denied\n','local access')
        if mode=='denied':
            try:
                pc.get(vm.LOCAL,honey,'/',agent='server1-refused')
            except (TimeoutError,ConnectionResetError,http.client.RemoteDisconnected):
                require(remote('cat /run/hdapp/recorded')==b'0\n','refused client logged')
                print(link,'different PC refused, count zero')
                continue
            raise ValueError('wrong client accepted')
        c=vm.HTTPConnection(vm.LOCAL,honey,timeout=5)
        before=time.time()
        c.request('GET','/?server1='+link,headers={'User-Agent':'server1-'+link})
        r=c.getresponse()
        require(r.status==200,'honey HTTP '+str(r.status))
        r.read()
        c.close()
        expected.append(('server1-'+link,before))
        if mode=='normal' and link=='usb':
            continue
        data = remote('labctl export')
        (folder/f'{link}-{due}.tar').write_bytes(data)
        print('UTC verified',pc.inspect(data,expected))
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            records = [json.loads(line) for f in archive if f.name.endswith('.jsonl')
                       for line in archive.extractfile(f).read().splitlines()]
            require(records and archive.getmember('journal.txt').size>0,'missing logs')
            print(link, due, len(records), 'records, journal', archive.getmember('journal.txt').size)


    if mode=='denied':
        remote('touch /home/lab/freeze')
    if mode=='stress':
        remote('labctl restart honey')
        time.sleep(3)
        remote(pc.READY)
        remote('labctl restart web')
        time.sleep(3)
        remote('systemctl status && journalctl --no-pager -n 30')
        pc.get(vm.LOCAL,ports[4],'/')
        pc.get(vm.LOCAL,ports_extra[1],'/')
        remote('touch /home/lab/freeze')


class StressDone(Exception):
    pass


if __name__ == '__main__':
    src, name, mode = sys.argv[1:]
    vm.command = command
    vm.services = services
    if mode in ('stress','denied'):
        pool=ThreadPoolExecutor(max_workers=1)
        job=None
        def launch(*args):
            global job
            require(job is None,'unexpected slot')
            job=pool.submit(services,*args)
        vm.services=launch
        wait=vm.probe.Probe.wait_until
        def guarded(self,end,marker=None):
            if job is None or marker is not None:
                return wait(self,end,marker)
            while vm.probe.clock()<end:
                if job.done():
                    job.result()
                    raise StressDone
                wait(self,min(end,vm.probe.clock()+100000000))
        vm.probe.Probe.wait_until=guarded
    try:
        vm.run(WORK/src, WORK/name, 'normal' if mode in ('stress','denied') else mode)
    except StressDone:
        lines=(WORK/name/'console.log').read_text()
        if mode=='stress':
            require('oom_kill 1' in lines and lines.count('RESTARTED honey-')==2 and 'AFTER_OOM' in lines,
                    'missing workload failure evidence')
        require(lines.count('SOAK return active=1 armed=1')==1 and 'VM finishing' not in lines
                and 'RAM frozen HTTP' in lines and 'VM intercepted RESTART2' in lines,
                'stress did not finish')
        print('STRESS DONE')
        sys.exit(0)
    vm.validate(WORK/name,mode)
