"""Exercise the real kernel policy on QEMU's non-hardware ICC paths."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess as sp
import sys
import threading
import time

from server4 import WORK, prev, require
import server1_pc as pc
import server1_vm as harness
import exercise as vm

VOTE = '/sys/devices/server3/bandwidth'


def contention(folder, stop):
    """Read cumulative counters in the wrapper's private PID namespace only."""
    with (folder/'host.tsv').open('x',buffering=1) as out:
        print('monotonic_s nice total_ticks idle_ticks iowait_ticks qemu_cpu_ns runnable_wait_ns',file=out)
        while not stop.wait(2):
            try:
                ticks=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
                cpu=wait=0
                for proc in Path('/proc').glob('[0-9]*'):
                    if not (proc/'comm').read_text().startswith('qemu-system'):
                        continue
                    for stat in proc.glob('task/*/schedstat'):
                        run,delay,_=map(int,stat.read_text().split())
                        cpu+=run
                        wait+=delay
                print(f'{time.monotonic():.3f}',os.getpriority(os.PRIO_PROCESS,0),
                      sum(ticks),ticks[3],ticks[4],cpu,wait,file=out)
            except (OSError,ValueError):
                # A thread may have exited during this read.
                continue


def check(line, expected):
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
        remote(pc.READY)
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
    status=remote(pc.VOTES)
    (folder/f'status-{due}.txt').write_bytes(status)
    require(b'fault_mask=0 fallback=0' in status and b'cooling=0 qos_errors=0 cap_kHz=0,0,0' in status
            and status.count(b'ready=1 irq=1')==2 and status.count(b'S4_MEM ')==4,
            'missing monitor, release or sampling proof')
    if due:
        return
    require(b'S4_MODEL' in remote("journalctl -k --no-pager | grep S4_MODEL"),'missing driver self-test')
    remote('test ! -w /sys/devices/server3/status')
    print('Model fallback, active floor, sensor steps, IRQ and boot readouts PASS',flush=True)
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
    if length=='short':
        result=remote(f'set -e; echo max > {VOTE}; echo medium > {VOTE}; cat {VOTE}',ports[2])
        check(result,'medium')
        time.sleep(157)
        check(remote('cat '+VOTE),'auto')
        journal=remote("journalctl -k --no-pager | grep 'server3.*icc rc='")
        (folder/'votes.txt').write_bytes(journal)
        require(b'mode=max' in journal and b'mode=medium' in journal and b'mode=auto' in journal,'vote log')
        print('Max to medium, timed withdrawal and kernel log PASS',flush=True)


if __name__=='__main__':
    length,name=sys.argv[1:]
    dest=WORK/name
    mode={'short':'blocked','long':'normal'}[length]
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
        vm.validate(dest,mode)
        require(list(slots)==list(range(0,300 if length=='short' else 1800,300)),'wrong PC slots')
        for job in slots.values():
            job.result()
    print(length,'all service slots and signed armed finish PASS')
