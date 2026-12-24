"""PC side of the short server5 VM. No network outside the loopback namespace."""
from pathlib import Path
import shlex
import sys
import time


def capture(remote,folder,phase):
    burst=folder.name.startswith('trial-burst-')
    def sample(n):
        line=remote('s22-health memory').decode().strip()
        v={k:int(x) for k,x in (w.split('=') for w in line.split())}
        for key in ('live_available_kib','live_slab_kib','sunreclaim_kib','shmem_kib',
                    'top_rss_kib','top_pid','reader_rss_kib','visible_rss','journal_kib'):
            if v.get(key,-1)<=0:
                raise ValueError(f'check=vm_{key} value={v.get(key,-1)} limit=>0')
        with (folder/'memory.txt').open('a') as f:
            print(n,line,file=f)
        print('sample',n,'journal',v['journal_kib'],'shmem',v['shmem_kib'],
              'available',v['live_available_kib'],'renew',v['renew'],flush=True)
    sample(phase)
    if not phase:
        last=remote('s22-health | tail -1')
        if b' top_rss_kib=' not in last:
            raise ValueError('check=old_monitor value=absent limit=last_row')
    if burst and phase in (0,120):
        # Synthetic local records only. Approximate the observed three records
        # per login without replaying identifiers, messages or real credentials.
        for start in range(0 if phase==0 else 20000,20000 if phase==0 else 40000,4000):
            program=f"""import socket
s=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
s.settimeout(5)
s.connect('/run/systemd/journal/socket')
for i in range({start},{start+4000}):
    payload='SYSLOG_IDENTIFIER=memtrial\\nSYSLOG_PID=%d\\nMESSAGE=fixture %d '%(1000+i//3,i)
    s.send((payload+'x'*68+'\\n').encode())
"""
            remote('python3 -IB -c '+shlex.quote(program))
            time.sleep(1)
            sample(start+4000)
    if burst and phase==240:
        # A datagram accepted by the socket does not prove a MESSAGE field
        # survived framing. Verify every complete payload in the rendered log.
        program="""import subprocess
log=subprocess.check_output(['journalctl','--no-pager','-q','-o','cat'])
records=[line for line in log.splitlines() if line.startswith(b'fixture ')]
print(len(records),sum(line==b'fixture %d '%i+b'x'*68 for i,line in enumerate(records)))
"""
        counts=tuple(map(int,remote('python3 -IB -c '+shlex.quote(program)).split()))
        print('journal count and exact sequence',counts,flush=True)
        if counts!=(40000,40000):
            raise ValueError(f'check=fixture_records value={counts} limit=(40000,40000)')


if __name__=='__main__':
    p=Path(sys.argv[1])
    s=p.read_text()
    for anchor,replacement in [
        ('    started=time.monotonic()', '    started=time.monotonic()\n    time.sleep(12)'),
        ("    if not due:\n        require((folder/'known_hosts')", """    if folder.name.startswith('trial-burst-'):
        # Isolate the additional logs from the short suite's login, export
        # and tool checks. Keep both peer proofs and station observation.
        from server573m_probe import capture
        pc.set_utc(usb)
        for offset in (0,120,240):
            time.sleep(max(0,started+offset-time.monotonic()))
            capture(remote,folder,offset)
        return
    if not due:
        require((folder/'known_hosts')"""),
        ('    vm.command=harness.command', '''    def bounded(src,trace,ports):
        cmd,net,ip=harness.command(src,trace,ports)
        cmd[cmd.index('-m')+1]='1536M'
        return cmd,net,ip
    vm.command=bounded'''),
        ('        for offset in (120,240):','''        from server573m_probe import capture
        capture(remote,folder,0)
        for offset in (120,240):'''),
        ("            print('Shortened PC export'", """            capture(remote,folder,offset)
            print('Shortened PC export'""")]:
        if s.count(anchor)!=1:
            raise ValueError(f'check=vm_anchor value={s.count(anchor)} limit=1')
        s=s.replace(anchor,replacement)
    compile(s,str(p),'exec')
    p.write_text(s)
