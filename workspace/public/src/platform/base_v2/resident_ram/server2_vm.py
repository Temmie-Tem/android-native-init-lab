"""Exercise the existing five-minute armed-finish fixture with server2's Debian tree."""
from concurrent.futures import ThreadPoolExecutor
import re
import subprocess as sp
import sys
import time

from server2 import CMDLINE, WORK, require
import server1_pc as pc
import server1_vm as harness
import exercise as vm


def test(folder, ports, boot, key):
    harness.original_services(folder,ports,boot,key,0)

    def cmd(port):
        return ['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes',
                '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={folder}/known_hosts',
                '-i',WORK/'vm-client','-p',str(port),'lab@'+vm.LOCAL]

    def remote(command,port=ports[5],timeout=30):
        result=sp.run(cmd(port)+[command],capture_output=True,timeout=timeout)
        with (folder/'ssh.err').open('ab') as log:
            log.write(result.stderr)
        require(not result.returncode,'SSH command failed: '+command[:20])
        return result.stdout

    line=remote('cat /proc/cmdline')
    require(line==CMDLINE.encode()+b'\n','forced command line mismatch')
    (folder/'cmdline').write_bytes(line)
    require(remote('cat /sys/fs/cgroup/system.slice/resident-ssh.service/cpuset.cpus.effective')==b'3\n',
            'SSH cpuset changed')
    pc.set_utc(cmd(ports[5]))
    remote(pc.READY)
    expected=[]
    for action in ('start','test','export'):
        if action!='export':
            for link,port in zip(('usb','wifi'),harness.ports_extra):
                agent='server2-'+link
                expected.append((agent,time.time()))
                pc.get(vm.LOCAL,port,'/?server2='+link,agent=agent)
        data=remote('labctl export',ports[5] if action=='export' else ports[2])
        (folder/(action+'.tar')).write_bytes(data)
        require(pc.inspect(data,expected)==len(expected),'wrong number of records')
        print(action,'PASS',len(expected),'records',flush=True)

    raw=remote('memlat',timeout=135)
    (folder/'memlat.txt').write_bytes(raw)
    rows=re.findall(rb'^cpu=(\d) KiB=(\d+) latency_ns=([0-9.]+) stream_MiB_s=([0-9.]+) verify=ok$',raw,re.M)
    require([(int(c),int(k)) for c,k,_,_ in rows]==[(c,1<<n) for c in range(8) for n in range(2,17)]
            and all(float(t)>0 and float(b)>0 for _,_,t,b in rows),'incomplete benchmark')
    remote('memlat 8 >/dev/null; test $? = 2 && ! memlat 0 3 && ! memlat 7 128')
    print('memlat 120 rows, all CPUs and invalid-argument controls PASS',flush=True)


if __name__=='__main__':
    dest=WORK/sys.argv[1]
    vm.command=harness.command
    with ThreadPoolExecutor(max_workers=1) as pool:
        jobs=[]
        def launch(folder,ports,boot,key,due):
            require(due==0 and not jobs,'unexpected PC slot')
            jobs.append(pool.submit(test,folder,ports,boot,key))
        vm.services=launch
        # The retained 300 s case deliberately blocks after the signed finish
        # and intercepted restart, so the model must also demonstrate a bite.
        vm.run(WORK/'vm-short',dest,'blocked')
        vm.validate(dest,'blocked')
        require(len(jobs)==1,'no PC slot')
        jobs[0].result()
    log=(dest/'console.log').read_text(errors='replace')
    require('clk: Not disabling unused clocks' in log and 'clk: Disabling unused clocks' not in log,
            'no positive CCF witness')
    print('forced cmdline and unused-clock skip PASS')
