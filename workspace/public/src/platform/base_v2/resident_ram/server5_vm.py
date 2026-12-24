"""Two isolated user NICs. H0 only, no live station registration."""
from concurrent.futures import ThreadPoolExecutor
import io
import os
import re
import subprocess as sp
import sys
import tarfile
import threading
import time
from pathlib import Path

import server5
from server4_thermal import threshold, HEAT_KERNEL
from server5 import require,sha
from server5_history import rows, hourly
server5.paths('server5')
WORK=server5.WORK
import server4_vm as previous
from server4_vm import vm, pc, harness


def slot(observer,due):
    # H0 only. Record the actual WLAN outcome and demand an authenticated
    # regular USB pull on every missed radio slot. Never send W or ! here.
    observer.banner=observer.diagnostic=False
    h=observer.exchange('H',due)
    ssh=observer.exchange('S',due)
    u=None
    if not h or due%300==0:
        u=observer.exchange('U',due)
        require(u and not u[3] and u[1]==due//30+1 and due*1000<=u[2]<(due+30)*1000,'USB gap')
    return h,ssh,u,None,dict(H=int(not h),S=int(not ssh),U=0),bool(h and h[3] or observer.ring.reset)


def repaired(ring,http,ssh,usb,wlan,due,duration,*,usb_lost=False,server5=False):
    records=ring.rows
    stop=threshold(sha(WORK/'Image')==HEAT_KERNEL)
    require(not server5 and due==duration==300 and http and ssh and usb and not wlan and not usb_lost
            and not ring.reset and len(records)==11 and records[-1]['elapsed']>=300000
            and records[0]['link'] and records[-1]['link'] and any(not r['link'] for r in records)
            and records[-1]['renew']>0 and all(not r['stop'] and r['kick_ok'] and r['soc']>35
                and 0<=r['battery']<45000 and r['cpu']<stop for r in records),'missing repair evidence')
    return 'H0_LINK_REPAIRED',[]


def ssh(folder,port,key):
    return ['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes','-oIdentityAgent=none',
            '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={folder}/known_hosts',
            '-i',key,'-p',str(port),'lab@'+vm.LOCAL]


def trial(folder,ports,boot,key,due,kind):
    started=time.monotonic()
    if kind!='home':
        harness.original_services(folder,ports,boot,key,due)
    else:
        # The H0 LAN source is now outside the PC SSH rule. Preserve the
        # authenticated PC path via USB and leave station traffic alone.
        public=vm.host_key(pc.get(vm.LOCAL,ports[4],'/host'),boot,key)
        (folder/'known_hosts').write_bytes(b'ram '+public)
    usb=ssh(folder,ports[5],WORK/'vm-client')
    operator=ssh(folder,ports[2],WORK/'model/operator')

    def remote(cmd,client=usb):
        r=sp.run(client+[cmd],stdin=sp.DEVNULL,capture_output=True,timeout=30)
        with (folder/'ssh.err').open('ab') as log:
            log.write(r.stderr)
        require(r.returncode==0,'SSH check failed '+cmd[:28])
        return r.stdout

    if not due:
        require((folder/'known_hosts').read_bytes()==b'ram '+(WORK/'model/host.pub').read_bytes(),'host identity')
        require(remote('cat /proc/cmdline')==server5.prev.CMDLINE.encode()+b'\n','command line')
        pc.set_utc(usb)
        remote(pc.READY)
        if kind=='short':
            # Only substitute the route to this isolated guest after the
            # normal authenticated host proof and both PC logins above.
            from contextlib import nullcontext
            from unittest.mock import patch
            import server5_pc as client
            require(remote('cat /etc/ssh/operators')==b'','expected empty operator list')
            public=WORK/'model/operator.pub'
            with patch.object(client,'connect',return_value=nullcontext((usb,key,folder,None,300,None))), \
                 patch.object(sys,'argv',['s22','add',str(public)]):
                client.main()
            print('s22 add from empty operator list PASS')
        require(remote('id -u',operator)==b'1000\n','operator login')
        print('Operator WLAN and PC login PASS')
        if kind=='home':
            from server5_pc import update
            pub=remote('cat /etc/ssh/operators')
            require(len(pub.splitlines())==1,'one operator expected')
            update(usb,key,'remove',pub)
            require(remote('cat /etc/ssh/operators')==b'','key was not removed')
            # Only our disposable, previously authorized operator. Verify
            # revocation and advertised auth methods without any passwords.
            for options in ([],['-oPreferredAuthentications=none'],
                            ['-oPreferredAuthentications=password']):
                check=sp.run(operator[:1]+options+operator[1:]+['id -u'],
                             stdin=sp.DEVNULL,capture_output=True,timeout=8,env=dict(os.environ,LC_ALL='C'))
                require(check.returncode==255 and not check.stdout and b'Permission denied (publickey)' in check.stderr,
                        'expected public-key-only denial')
            print('Revoked key, no identity and password method refused PASS')
            update(usb,key,'add',pub)
            require(remote('cat /etc/ssh/operators')==pub,'key was not restored')
            require(remote('id -u',operator)==b'1000\n','restored key')
            print('Authenticated key remove and add PASS')
            require(b'PasswordAuthentication no' in remote('cat /etc/ssh/home.conf'),'password setting')
            print('Operator list and policy PASS')
        output=remote("""set -e
test "$BASH" -ef /bin/bash
test "$LANG" = C.UTF-8
test "$(date +%z)" = +0900
test -s /etc/ssl/certs/ca-certificates.crt
test ! -r /etc/ssh/host && test ! -w /etc/ssh/operators
export TERM=xterm-256color
nano --version | grep -F 'version 8.4'
htop --version | grep -F 'htop 3.4.1'
bash --login -ic 'test "${BASH_COMPLETION_VERSINFO[0]}" = 2 && complete -p -D && _comp_load ssh && complete -p ssh'
ps -e >/dev/null
ip link >/dev/null
ss -lnt >/dev/null
test "$(readlink /usr/bin/top)" = busybox
top -bn1
tree /home/lab/work

s22-health welcome
busybox --list
""")
        (folder/'tools.txt').write_bytes(output)
        require(b'Memory votes' in output and re.search(rb'^Mem: \d+K used, \d+K free,',output,re.M), 'welcome or top')
        print('Tools, locale, time zone and health PASS')
    want=[]
    for link,port in zip(('usb','wifi'),harness.ports_extra):
        agent='server5-'+link
        want.append((agent,time.time()))
        pc.get(vm.LOCAL,port,'/?server5='+link,agent=agent)
    if due%1800==0:
        data=remote('labctl export')
        (folder/f'export-{due}.tar').write_bytes(data)
        require(pc.inspect(data,want)==2*(1+due//300),'data export')
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            require(b'S5 minute=0' in tar.extractfile('minutes.txt').read(),'ring export')
    data=remote('cat /server5-health')
    (folder/f'minutes-{due}').write_bytes(data)
    minutes=rows(data)
    require(len(minutes)==due//60+1 and len(data)==361*448 and
            all(r['probe_max_ms']<5000 and r['soc']>35 and r['llcc_peak'] and r['ddr_peak']
                and r['available_kib']>0 for r in minutes),'minute telemetry')
    print('PC',due,'PASS',len(minutes),'minutes',list(hourly(minutes))[-1:])
    if kind=='short':
        # Shorten the first and second collection times around the outage.
        # Key continuity and service checks run over USB while WLAN is down.
        for offset in (120,240):
            time.sleep(max(0,started+offset-time.monotonic()))
            snapshot=remote('labctl export')
            (folder/f'export-{offset}.tar').write_bytes(snapshot)
            require(pc.inspect(snapshot)==2,'export continuity')
            with tarfile.open(fileobj=io.BytesIO(snapshot)) as tar:
                batch=rows(tar.extractfile('minutes.txt').read())
            require(len(batch)==1+offset//60,'missing minute records')
            require(all(not r['growth_warn'] and r['free_kib'] for r in batch),'memory growth warning')
            if offset==120:
                require(not batch[-1]['wifi'],'missing WLAN loss')
            else:
                r=batch[-1]
                require(r['wifi'] and r['reconnects'] and r['renew'] and r['rx'] and r['tx'],'no recovery')
                require(remote('id -u',operator)==b'1000\n','login after rebind')
            print('Shortened PC export',offset,'PASS',list(hourly(batch)))
    if kind=='long' and due==0:
        # Two normal authenticated sessions fill one peer's allowance.
        # The PC and the resident health check keep their own listener.
        with sp.Popen(operator+['echo ready; sleep 18'],stdout=sp.PIPE,stderr=sp.DEVNULL) as peer:
            require(peer.stdout.readline()==b'ready\n','first operator')
            require(remote('id -u',operator)==b'1000\n' and remote('id -u')==b'1000\n'
                    and peer.poll() is None,'USB reservation')
            require(peer.wait(timeout=24)==0,'operator session end')
        print('Two allowed operator sessions plus reserved PC PASS')
    if kind=='long' and due==3300:
        time.sleep(max(0,started+240-time.monotonic()))
        final=remote('labctl export')
        (folder/'export-final.tar').write_bytes(final)
        require(pc.inspect(final)==24,'final export')
        last=rows(remote('cat /server5-health'))
        require(len(last)==60 and all(not r['growth_warn'] for r in last),'growth or minute gap')
        print('Final snapshot PASS',list(hourly(last)))


def run(kind,name):
    require(os.getpriority(os.PRIO_PROCESS,0)==0 and os.sched_getaffinity(0)=={2,4,5,7,9,11},
            'normal priority and pinned cores required')
    dest=WORK/name
    image=WORK/('vm-'+kind)
    vm.command=harness.command
    allocate=vm.lab.listen_port
    used=set()
    def unique_port():
        for _ in range(64):
            value=allocate()
            if value not in used:
                used.add(value)
                return value
        raise RuntimeError("no free loopback port")
    vm.lab.listen_port=unique_port
    if kind=='floor':
        import socket
        original=vm.probe.Probe.exchange
        def floor_checks(observer,op,due):
            reply=original(observer,op,due)
            require(op=='A' and reply,'no signed permit')
            ports=observer.ports
            public=vm.host_key(pc.get(vm.LOCAL,ports[4],'/host'),str(vm.uuid.UUID(bytes=observer.ring.boot)),
                               (image/'keys/wifi.key').read_bytes())
            (dest/'known_hosts').write_bytes(b'ram '+public)
            require(pc.get(vm.LOCAL,ports[6],'/')==b'resident-ok\n','WLAN control')
            cmd=ssh(dest,ports[5],WORK/'vm-client')
            status=sp.check_output(cmd+['cat /run/home-test'],timeout=8,stderr=sp.DEVNULL).decode()
            expected={'passwordauthentication no','authenticationmethods publickey','permitrootlogin no',
                      'kbdinteractiveauthentication no','disableforwarding yes','maxsessions 1','allowusers lab',
                      'authorizedkeysfile /etc/ssh/operators'}
            require(expected<=set(status.splitlines()),'effective home policy')
            try:
                with socket.create_connection((vm.LOCAL,ports[2]),timeout=2) as client:
                    banner=client.recv(256)
            except (TimeoutError,ConnectionResetError):
                banner=b''
            require(not banner,'SSH reached from excluded source')
            print('Off-subnet SSH blocked, WLAN control and effective sshd policy PASS')
            return reply
        vm.probe.Probe.exchange=floor_checks
        vm.run(image,dest,'http')
        log=(dest/'console.log').read_text(errors='replace')
        end,=pc.reasons(log.splitlines())
        require('name=battery_pct value=35 limit=35 ' in end and 'VM finishing' not in log
                and 'SOAK return active=1 armed=1 rows=1' in log and 'VM intercepted RESTART2 download' in log
                and re.search(r'^VM end .* starts=1 pings=\d+ stops=0$',log,re.M)
                and log.rfind('RAM feed')<log.index(end)<log.index('SOAK return'),'floor return')
        print('36 accepted, 35 returned armed PASS')
        return
    seconds=3600 if kind=='long' else 300
    if kind in ('short','home'):
        vm.probe.observe_slot=vm.classify.observe_slot=slot
        vm.classify.verdict=repaired
    jobs={}
    with ThreadPoolExecutor(max_workers=1) as pool:
        def launch(folder,ports,boot,key,due):
            if due%300:
                return
            for job in jobs.values():
                require(job.done(),'PC slot overrun')
                job.result()
            jobs[due]=pool.submit(trial,folder,ports,boot,key,due,kind)
            jobs[due].add_done_callback(lambda job: print('PC slot',due,
                'ok' if not job.exception() else str(job.exception())[:80]))
        vm.services=launch
        stop=threading.Event()
        monitor=threading.Thread(target=previous.contention,args=(dest,stop),daemon=True)
        monitor.start()
        try:
            vm.run(image,dest,'normal',duration=seconds)
        finally:
            stop.set()
            monitor.join()
        vm.validate(dest,'normal',duration=seconds)
        for job in jobs.values():
            job.result()
        require(list(jobs)==list(range(0,seconds,300)),'PC cadence')
        text=(dest/'console.log').read_text(errors='replace')
        end,=pc.reasons(text.splitlines())
        require('name=complete_ms' in end and text.index(end)<text.index('SOAK return'),'diagnosis')
        require(len(pc.PROBE.findall(text))==len((dest/'health.tsv').read_text().splitlines())-1>0,'host counters')
        print(kind,'PASS',end)


if __name__=='__main__':
    run(*sys.argv[1:])
