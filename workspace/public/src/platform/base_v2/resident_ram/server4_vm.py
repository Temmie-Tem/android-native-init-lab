"""Exercise the real kernel policy on QEMU's non-hardware ICC paths."""
from concurrent.futures import ThreadPoolExecutor
import os
import re
from pathlib import Path
import subprocess as sp
import sys
import threading
import time

from server4 import WORK, prev, require, sha
from server4_thermal import HEAT_KERNEL, PRIME
import server1_pc as pc
import server1_vm as harness
import exercise as vm

VOTE = '/sys/devices/server3/bandwidth'


def counters():
    # The first eight counters include steal and exclude double-counted guest time.
    rows=Path('/proc/stat').read_text().splitlines()
    host=list(map(int, rows[0].split()[1:9]))
    pinned={f'cpu{i}' for i in os.sched_getaffinity(0)}
    selected=[list(map(int,r.split()[1:9])) for r in rows if r.split()[0] in pinned]
    cores=list(map(sum,zip(*selected)))
    return (sum(host),host[3],host[4],host[7],sum(cores),cores[3],cores[7])


def contention(folder, stop):
    """Associate every completed probe with host counters since the previous probe."""
    with (folder/'host.tsv').open('x',buffering=1) as out, (folder/'health.tsv').open('x',buffering=1) as health:
        print('monotonic_s nice total idle iowait steal selected selected_idle selected_steal cpu_ns wait_ns',file=out)
        print('start_ms end_ms work_ms cycle_ms previous_age_ms idle_pct steal_pct selected_idle_pct selected_steal_pct',file=health)
        last=counters()
        offset=0
        while True:
            final=stop.wait(.5)
            ticks=counters()
            cpu=wait=0
            try:
                for proc in Path('/proc').glob('[0-9]*'):
                    if not (proc/'comm').read_text().startswith('qemu-system'):
                        continue
                    for stat in proc.glob('task/*/schedstat'):
                        run,delay,_=map(int,stat.read_text().split())
                        cpu+=run
                        wait+=delay
            except (OSError,ValueError):
                cpu=wait=-1
            print(f'{time.monotonic():.3f}',os.getpriority(os.PRIO_PROCESS,0),*ticks,cpu,wait,file=out)
            console=folder/'console.log'
            if console.exists():
                with console.open('rb') as stream:
                    stream.seek(offset)
                    for raw in stream:
                        if not raw.endswith(b'\n'):
                            break
                        offset+=len(raw)
                        match=pc.PROBE.search(raw.decode('ascii','ignore'))
                        if not match:
                            continue
                        total,idle,_,steal,part,free,lost=[x-y for x,y in zip(ticks,last)]
                        values=[v.split('=')[1] for v in match[0].split()[1:]]
                        print(*values,*(f'{100*x/max(1,n):.3f}' for x,n in
                              [(idle,total),(steal,total),(free,part),(lost,part)]),file=health)
                        last=ticks
            if final:
                return


def check(line, expected):
    if length=='control':
        from server3_vm import check as check3
        return check3(line,'off' if expected=='auto' else expected)
    fields = dict(x.split('=') for x in line.decode().split())
    llcc, ddr = {'auto':(0,0), 'medium':(9600000,6220000), 'max':(17056000,12784000)}[expected]
    require(fields['mode']==expected and fields['model']=='1' and fields['units']=='kBps'
            and fields['tag']=='3' and int(fields['llcc_req'])==llcc and int(fields['llcc_peak'])==max(llcc,4577000)
            and int(fields['llcc_avg'])==0 and int(fields['ddr_req'])==ddr
            and int(fields['ddr_avg'])==240000 and int(fields['ddr_peak'])==max(2086000,ddr),
            'wrong simulated aggregate')


def trial(folder, ports, boot, key, due):
    harness.original_services(folder,ports,boot,key,due)

    def ssh(port):
        return ['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes',
                '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={folder}/known_hosts',
                '-i',WORK/'vm-client','-p',str(port),'lab@'+vm.LOCAL]

    def remote(command,port=ports[5],timeout=35):
        result=sp.run(ssh(port)+[command],capture_output=True,timeout=timeout)
        with (folder/'ssh.err').open('ab') as log:
            log.write(result.stderr)
        require(not result.returncode,'remote failed: '+command[:32])
        return result.stdout

    if not due:
        require(remote('cat /proc/cmdline')==prev.CMDLINE.encode()+b'\n','wrong kernel arguments')
        pc.set_utc(ssh(ports[5]))
        health=pc.health(remote(pc.HEALTH+' && ('+pc.READY+')'))
        require(health[0]=='S4_RUNNING' and health[1].startswith('S4_PROBE '),'missing health')
        if length=='control':
            pc.transfer(ssh(ports[2]),'wifi',folder,64,upload_only=True)
            result=remote(pc.COMPARE,timeout=135)
            (folder/'compare-control.txt').write_bytes(result)
            require(len([r for r in result.splitlines() if r.startswith(b'cpu=7 ') and
                         r.endswith(b'verify=ok')])==60,'control comparison')
        else:
            result=pc.automatic(ssh(ports[2]),lambda cmd: remote(cmd,timeout=135),folder)
            require(result.count(b'S4_MEM ')==32,'missing comparison snapshots')
        rows=[line for line in result.splitlines() if line.startswith(b'mode=')]
        for i,level in enumerate(('auto','medium','max','auto')):
            check(rows[2*i],level)
            check(rows[2*i+1],level)
        print('Wi-Fi upload, four CPU7 sweeps, 60 rows and aggregate peaks PASS',flush=True)
    expected=[]
    for link,port in zip(('usb','wifi'),harness.ports_extra):
        agent='server4-'+link
        expected.append((agent,time.time()))
        pc.get(vm.LOCAL,port,'/?server4='+link,agent=agent)
    data=remote('labctl export',ports[2])
    (folder/f'export-{due}.tar').write_bytes(data)
    require(pc.inspect(data,expected)==2*(1+due//300),'wrong cumulative records')
    print('HoneyDispatch GETs and UTC export PASS',due,flush=True)
    check(remote('cat '+VOTE),'auto')
    status=remote(pc.VOTES if length!='control' else 'cat '+VOTE)
    (folder/f'status-{due}.txt').write_bytes(status)
    if length!='control':
        prime=PRIME if sha(WORK/'Image')==HEAT_KERNEL else 0
        cap=f'cooling=0 qos_errors=0 cap_kHz=0,0,{prime}'.encode()
        require(b'fault_mask=0 fallback=0' in status and cap in status
                and status.count(b'ready=1 irq=1')==2 and status.count(b'S4_MEM ')==4,
                'missing monitor, release or sampling proof')
    if due:
        return
    if length=='control':
        require(b'server3' in remote("journalctl -k --no-pager | grep server3"),'control journal')
    else:
        require(b'S4_MODEL' in remote("journalctl -k --no-pager | grep S4_MODEL"),'missing driver self-test')
        print('Model fallback, active floor, sensor steps, IRQ and boot readouts PASS',flush=True)
    remote('test ! -w /server4-health && test ! -w /sys/devices/server3/status')
    require(remote('cat /sys/devices/server3/dram')==b'model=1 dram=unavailable\n','false clock')
    remote(f"""python3 -IB - <<'PY'
import os, errno
for value in (b'1',b'low',b'maximum',b'max extra',b'max\\x00off'):
    fd=os.open('{VOTE}',os.O_WRONLY)
    try:
        os.write(fd,value)
    except OSError as exc:
        assert exc.errno==errno.EINVAL
    else:
        raise ValueError('bad mode accepted')
    finally:
        os.close(fd)
PY""")
    check(remote('cat '+VOTE),'auto')
    print('Invalid inputs rejected PASS',flush=True)
    for link,port in [('usb',ports[5]),('wifi',ports[2])]:
        pc.transfer(ssh(port),link,folder,2)
    print('Both SSH directions and links verified',flush=True)
    if length!='long':
        result=remote(f'set -e; echo max > {VOTE}; echo medium > {VOTE}; cat {VOTE}',ports[2])
        check(result,'medium')
        time.sleep(157)
        check(remote('cat '+VOTE),'auto')
        journal=remote("journalctl -k --no-pager | grep 'server3.*icc rc='")
        (folder/'votes.txt').write_bytes(journal)
        idle=b'mode=off' if length=='control' else b'mode=auto'
        require(b'mode=max' in journal and b'mode=medium' in journal and idle in journal,'vote log')
        print('Max to medium, timed withdrawal and kernel log PASS',flush=True)


if __name__=='__main__':
    length,name=sys.argv[1:]
    dest=WORK/name
    mode={'control':'blocked','short':'blocked','long':'normal'}[length]
    require(os.getpriority(os.PRIO_PROCESS,0)==0 and os.sched_getaffinity(0)=={0,1,3,6,8,10},
            'launch with normal priority and six physical performance cores')
    vm.command=harness.command
    slots={}
    with ThreadPoolExecutor(max_workers=1) as pool:
        def launch(folder,ports,boot,key,due):
            require(due not in slots and all(job.done() for job in slots.values()),'PC slot overrun')
            for job in slots.values():
                job.result()
            slots[due]=pool.submit(trial,folder,ports,boot,key,due)
            slots[due].add_done_callback(lambda job: print('PC slot',due,
                'ok' if job.exception() is None else type(job.exception()).__name__,flush=True))
        vm.services=launch
        stop=threading.Event()
        monitor=threading.Thread(target=contention,args=(dest,stop),daemon=True)
        monitor.start()
        try:
            vm.run(WORK/('vm-'+length),dest,mode)
        finally:
            stop.set()
            monitor.join()
            text=(dest/'console.log').read_text(errors='replace')
            for record in pc.reasons(text.splitlines()):
                print(record,flush=True)
        vm.validate(dest,mode)
        require(list(slots)==list(range(0,1800 if length=='long' else 300,300)),'wrong PC slots')
        for job in slots.values():
            job.result()
        require(len(pc.PROBE.findall(text))==len((dest/'health.tsv').read_text().splitlines())-1>0,
                'missing host counters')
        end,=pc.reasons(text.splitlines())
        require('name=complete_ms' in end and text.index(end)<text.index('SOAK return'),'terminal diagnosis')
    print(length,'all service slots and signed armed finish PASS')
