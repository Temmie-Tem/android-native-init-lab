"""Run two fresh ARM64 kernels in one QEMU process. Never operate real USB."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess as sp
import sys
import time
import uuid
from unittest.mock import patch

import server5

name,mode,trial=sys.argv[1:]
assert name in ('restart1','stall1','restart2') and mode in ('normal','silent','invalid','stuck','offline','late','repro')
assert os.readlink('/proc/self/ns/net')!=os.environ['OUTER_NET']
assert [n for i,n in socket.if_nameindex()]==['lo']
server5.paths(name)
from server5 import WORK as w
import exercise as vm
from exercise import station,probe,lab,sta,require,read,publish
src=w/'vm-trial'
out=w/trial
os.chdir(out)  # QMP uses a short relative path under the private, writable trial.
console=out/'console.log'
wifi=(src/'keys/wifi.key').read_bytes()
assert vm.ARMED and vm.sha(w/'Image')=='796148ea726573859ebfb1d587c11112b2da325efcc17a825de1a28614c5a670'
ports=[]
while len(ports)<7:
    port=lab.listen_port()
    if port not in ports: ports.append(port)
cmd,net,ip=vm.command(src,out/'lan.pcap',ports)
cmd.remove('-no-reboot')
cmd[cmd.index('-smp')+1]='8'
cmd+=['-append',mode,'-qmp','unix:qmp,server=on,wait=off','-trace','enable=arm_psci_call,file='+str(out/'psci.log')]
value=dict(sta.config(src),lan_plan=net,variant='BV21',study='BV2-'+name.upper(),duration=300)
ctx,cert=station.tls_context(value)
now=probe.clock()
bound=dict(from_ns=now,end_ns=now+145*10**9,kernel=vm.sha(w/'Image'),fixture=vm.sha(src/vm.INITRD),network=net)
publish(out/'owner.json',bound)


def watch():
    require(guest.poll() is None and console.stat().st_size<2000000 and
            probe.clock()-now<517*10**9,'VM exit or time bound')
    return console.read_bytes()


def until(token,seconds):
    end=time.monotonic()+seconds
    while token not in watch():
        require(time.monotonic()<end,'timeout '+token.decode())
        time.sleep(.2)


def guard():
    require(probe.clock()<bound['end_ns'],'startup expired')


def capture(_,value,boot,expected,guard,folder):
    packet,_=udp.recvfrom(165)
    station.check_packet(value,boot,packet,ip,expected)
    publish(folder/'vm-frame.json',dict(expected=expected.hex(),raw=packet.hex()))


def permitted():
    while not select.select([udp],[],[],.2)[0]:
        watch()
        guard()
    allowed=station.consume_route(udp,value,out,guard,bound,virtual=True)
    until(b'SOAK VM listening',26)
    with socket.create_connection((vm.LOCAL,ports[3]),timeout=8) as client, ctx.wrap_socket(client) as tls:
        with patch.object(station,'listen',capture):
            station.exchange(tls,udp,cert,value,out,guard,bound,virtual=True)
    report=station.decode(out,value,bound,virtual=True)
    require(report['boot']==allowed and report['send_accepted'] and len(report['events'])==27,'STA1')
    boot=uuid.UUID(allowed).bytes
    key=hmac.digest(wifi,b'SK02'+boot,'sha256')

    class Observer(probe.Probe):
        protocol=vm.bv21.Service
        permit_seconds=100
        station_slots=True

    observer=Observer(out,key,ports,watch,300,1)
    until(b'SOAK wire ready',20)
    require(observer.exchange('A',0) and observer.ring.boot==boot,'full USB permit')
    start=probe.clock()
    observer.log(epoch=start)
    for due in (0,60):
        observer.wait_until(start+(due+5)*10**9)
        h,ssh,usb,_,misses,stop=probe.observe_slot(observer,due)
        require(h and ssh and (due or usb) and not stop,'missing primary contacts')
        if due==0:
            observer.boot=boot
            observer.protocol.retain(observer)
            vm.services(out,ports,allowed,wifi,due)
            if mode=='late':
                # HoneyDispatch is gated by authenticated UTC. Without that
                # step honey.slice may legitimately be absent (ENOENT).
                import server1_pc as pc
                ssh=['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentityAgent=none',
                     '-oIdentitiesOnly=yes','-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',
                     f'-oUserKnownHostsFile={out}/known_hosts','-i',w/'vm-client',
                     '-p',str(ports[5]),'lab@'+vm.LOCAL]
                pc.set_utc(ssh)
                ready=sp.run(ssh+[pc.READY],capture_output=True,timeout=32)
                require(ready.returncode==0,'HoneyDispatch did not start after UTC')
                test='test -f /sys/fs/cgroup/honey.slice/cgroup.freeze && test -f /sys/fs/cgroup/system.slice/cgroup.freeze'
                require(sp.run(ssh+[test],capture_output=True,timeout=10).returncode==0,'missing active slice')
                print('UTC and active HoneyDispatch slice PASS')
        print('primary slot',due,'PASS')
    return allowed


def reset_event():
    with socket.socket(socket.AF_UNIX) as qmp:
        qmp.settimeout(4)
        qmp.connect('qmp')
        with qmp.makefile('rb') as lines:
            require('QMP' in json.loads(lines.readline()),'no QMP')
            ops=[dict(execute='qmp_capabilities')]
            if mode=='offline': ops.append(dict(execute='set_link',arguments=dict(name='lan',up=False)))
            for op in ops:
                qmp.sendall(json.dumps(op).encode()+b'\n')
                while True:
                    r=json.loads(lines.readline())
                    if 'event' not in r: break
                require('return' in r,'virtual link unchanged')
            qmp.settimeout(46)
            while True:
                event=json.loads(lines.readline())
                if event.get('event')=='RESET' and event['data'].get('guest'):
                    elapsed=(probe.clock()-observed_feed)//10**6
                    publish(out/'reset.json',dict(event=event,elapsed=elapsed))
                    print('QMP guest reset, host ms from feed observation',elapsed)
                    return elapsed


def rescue():
    until(b'check=local_ssh ',100)
    if mode=='stuck':
        return
    if mode=='silent':
        return
    from http.client import HTTPConnection
    c=HTTPConnection(vm.LOCAL,ports[6],timeout=6)
    c.request('GET','/host')
    resp=c.getresponse()
    data=resp.read(321)
    c.close()
    boot=str(uuid.UUID(data[8:44].decode()))
    require(boot!=first,'reused identity')
    public=vm.host_key(data,boot,wifi)
    require(public==(w/'model/host.pub').read_bytes(),'host key mismatch')
    known=out/'rescue_hosts'
    known.write_bytes(b'ram '+public)
    rc=sp.run(['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentityAgent=none','-oIdentitiesOnly=yes',
               '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={known}',
               '-i',w/'model/operator','-p',str(ports[2]),'lab@'+vm.LOCAL,'id -u'],
              capture_output=True,timeout=12)
    require(rc.returncode==0 and rc.stdout==b'1000\n','rescue SSH')
    print('local WLAN pinned rescue SSH PASS')


with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp,console.open('xb',buffering=0) as log:
    udp.bind((vm.LOCAL,station.LAN_PORT))
    udp.settimeout(95)
    guest=sp.Popen(cmd,stdout=log,stderr=sp.STDOUT,stdin=sp.DEVNULL,cwd=out,
                   env=dict(LD_LIBRARY_PATH=str(w/'qemu/lib/x86_64-linux-gnu'),LANG='C',TMPDIR=str(out)))
    first=None
    try:
        if mode in ('normal','offline','stuck','late'):
            first=permitted()
            until(b'check=verified_feed ',20)
            observed_feed=probe.clock()
            if name=='stall1':
                delay=reset_event()
                require(31500<=delay<38000,f'check=vm_reset_ms value={delay} limit=31500..37999')
            elif mode=='offline':
                # Drop the second link at re-entry. For the faster plain
                # reset, the 32 s pre-association dwell leaves ample time.
                until(b'check=neutral_restart ',3)
                with socket.socket(socket.AF_UNIX) as s:
                    s.settimeout(5)
                    s.connect('qmp')
                    lines=s.makefile('rb')
                    require('QMP' in json.loads(lines.readline()),'no QMP')
                    for op in [dict(execute='qmp_capabilities'),dict(execute='set_link',arguments=dict(name='lan',up=False))]:
                        s.sendall(json.dumps(op).encode()+b'\n')
                        r=json.loads(lines.readline())
                        while 'event' in r:r=json.loads(lines.readline())
                        require('return' in r,'link down')
                    lines.close()
            if mode!='offline':
                # Consume nothing on re-entry. Prove the actual owner refuses
                # an authenticated new route before it could send any reply.
                old=read(out/'route-consumed.json')
                second_request,_=udp.recvfrom(97,socket.MSG_PEEK)
                require(station.route_request(second_request,value)!=first,'duplicate route')
                # Even granting a fresh time window to this negative test,
                # the decision file must still bar another reply.
                test_window=dict(bound,from_ns=probe.clock(),end_ns=probe.clock()+5*10**9)
                try:
                    station.consume_route(udp,value,out,lambda:watch(),test_window,virtual=True)
                except FileExistsError:
                    require(old==read(out/'route-consumed.json'),'overwrote original decision')
                except ValueError:
                    raise
                else:
                    raise ValueError('second grant')
        elif mode=='repro':
            require(name=='restart1','control fixture')
            raw,_=udp.recvfrom(97)
            station.route_request(raw,value)
            sent=int.from_bytes(raw[56:64],'big')
            require(sent+8000>47000,f'check=control_poll_end value={sent+8000} limit=>47000')
            print('authenticated request at',sent,'ms, deliberately silent')
        elif mode=='invalid':
            raw,peer=udp.recvfrom(97)
            station.route_request(raw,value)
            udp.sendto(bytes(32),peer)
        if mode not in ('offline','repro'): rescue()
        require(guest.wait(timeout=160)==0,'QEMU exit')
    finally:
        if guest.poll() is None:
            guest.kill()
            guest.wait(timeout=5)
text=console.read_text(errors='replace')
n=2 if first else 1
tags=re.findall(r'TRIAL check=boot_tag value=(\d+)',text)
require(len(tags)==len(set(tags))==n and text.count('VM guardian ready')==n,'boot count')
require(text.count('check=verified_feed ')==int(bool(first)),'action count')
require(text.count('check=neutral_restart ')==int(first is not None and name!='stall1'),'neutral count')
require(text.count('check=withhold ')==int(first is not None and name=='stall1'),'stall count')
require('VM intercepted RESTART2 download' in text and 'stops=0' in text,'terminal')
if first:
    require(tags[0]==str(int.from_bytes(hashlib.sha256(first.encode()).digest()[:4],'big')),'first identity')
    if name=='stall1':
        match=re.search('G0Q_WDT_MODEL_BITE elapsed_ms=(\\d+)',text)
        if match: require(32000<=int(match[1])<38000,'modeled bite')
        require((out/'reset.json').is_file() and text.count('check=neutral_restart ')==0,'missing guest reset')
if mode=='late':
    for word in ('check=download_inhibited_ms','check=freeze_system value=1','check=freeze_honey value=1'):
        require(word in text,'no late inhibition '+word)
    require(text.count('VM intercepted RESTART2 download')==1,'late Download')
if mode=='repro':
    t=int(re.search(r'VM intercepted RESTART2 download ms=(\d+)',text)[1])
    require(47000<=t<sent+8000,f'check=control_exit value={t} limit=47000..{sent+7999}')
    require('check=route_reply_bytes' not in text and 'check=rescue ' not in text,'unexpected rescue')
elif mode=='stuck':
    require('name=guard_cpu_ms' in text,'stuck guard')
elif mode=='offline':
    require('check=local_ssh ' not in text,'radio unexpectedly available')
else:
    require(re.search(r'check=rescue_end value=12\d{4}',text),'missing rescue finish')
print('PASS',name,mode,n,'boot(s), one Download, no disk')
