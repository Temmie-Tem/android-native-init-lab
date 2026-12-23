"""Exercise the real kernel policy on QEMU's non-hardware ICC paths."""
from concurrent.futures import ThreadPoolExecutor
import re
import subprocess as sp
import sys
import time

from server3 import WORK, prev, require
import server1_pc as pc
import server1_vm as harness
import exercise as vm

VOTE = '/sys/devices/server3/bandwidth'


def check(line, expected):
    fields = dict(x.split('=') for x in line.decode().split())
    llcc, ddr = {'off':(0,0), 'medium':(9600000,6220000), 'max':(17056000,12784000)}[expected]
    require(fields['mode']==expected and fields['model']=='1' and fields['units']=='kBps'
            and fields['tag']=='3' and int(fields['llcc_req'])==int(fields['llcc_peak'])==llcc
            and int(fields['llcc_avg'])==0 and int(fields['ddr_req'])==ddr
            and int(fields['ddr_avg'])==240000 and int(fields['ddr_peak'])==max(700000,ddr),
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
    expected=[]
    for link,port in zip(('usb','wifi'),harness.ports_extra):
        agent='server3-'+link
        expected.append((agent,time.time()))
        pc.get(vm.LOCAL,port,'/?server3='+link,agent=agent)
    data=remote('labctl export',ports[2])
    (folder/f'export-{due}.tar').write_bytes(data)
    require(pc.inspect(data,expected)==2*(1+due//300),'wrong cumulative records')
    print('HoneyDispatch GETs and UTC export PASS',due,flush=True)
    check(remote('cat '+VOTE),'off')
    if due:
        return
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
    check(remote('cat '+VOTE),'off')
    result=remote(pc.COMPARE,timeout=135)
    (folder/'compare.txt').write_bytes(result)
    rows=result.splitlines()
    require(len(rows)==68,'missing benchmark records')
    for i,level in enumerate(('off','medium','max','off')):
        check(rows[17*i],level)
        check(rows[17*i+16],level)
        for j in range(15):
            row=rows[17*i+1+j]
            match=re.fullmatch(rb'cpu=7 KiB=(\d+) latency_ns=([0-9.]+) stream_MiB_s=([0-9.]+) verify=ok',row)
            require(match and int(match[1])==4<<j and min(float(match[2]),float(match[3]))>0,'bad memlat')
    print('Four CPU7 sweeps, 60 rows, aggregate peaks, invalid inputs PASS',flush=True)
    if length=='short':
        result=remote(f'set -e; echo max > {VOTE}; echo medium > {VOTE}; cat {VOTE}',ports[2])
        check(result,'medium')
        time.sleep(157)
        check(remote('cat '+VOTE),'off')
        journal=remote("journalctl -k --no-pager | grep 'server3.*icc rc='")
        (folder/'votes.txt').write_bytes(journal)
        require(b'mode=max' in journal and b'mode=medium' in journal and b'mode=off' in journal,'vote log')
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
        vm.run(WORK/('vm-'+length),dest,mode)
        vm.validate(dest,mode)
        require(list(slots)==list(range(0,300 if length=='short' else 1800,300)),'wrong PC slots')
        for job in slots.values():
            job.result()
    print(length,'all service slots and signed armed finish PASS')
