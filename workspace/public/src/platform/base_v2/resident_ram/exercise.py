"""Real time BV21 over two emulated NICs. Only for the isolated VM wrapper."""
import hmac
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess as sp
import sys
import time
from unittest.mock import patch
import uuid

from ram_build import INITRD, ARMED, WORK, sha, require
sys.path.insert(0,str(WORK/'lean'))
import s22plus_lean_station as lean_station
import station_soak_vm as lab
import bv21
import probe
import classify
from s22plus_native_records_v3 import publish, read

sta = lab.sta
station = lean_station.station
require(station is sta.station and Path(station.__file__).parent==WORK/'lean','lean station copy')
LOCAL = socket.gethostbyname('localhost')


def host_key(body, boot, key):
    require(120<len(body)<320 and body.startswith(b'RAMSSH01'+boot.encode()+b'\n')
            and hmac.compare_digest(body[-32:],hmac.digest(key,body[:-32],'sha256')),
            'unverified SSH identity')
    public=body[45:-32]
    require(re.fullmatch(rb'ssh-ed25519 [A-Za-z0-9+/=]+ ram-host\n', public),'wrong host key')
    return public


def services(folder, ports, boot, key, due):
    for interface, http, ssh in [('usb',ports[4],ports[5]),('lan',ports[6],ports[2])]:
        def get(path):
            c=HTTPConnection(LOCAL,http,timeout=4)
            try:
                c.request('GET',path)
                reply=c.getresponse()
                require(reply.status==200,'HTTP failed')
                return reply.read(321)
            finally:
                c.close()
        require(get('/')==b'resident-ok\n','wrong body')
        public=host_key(get('/host'),boot,key)
        path=folder/'known_hosts'
        if not path.exists():
            path.write_bytes(b'ram '+public)
        require(path.read_bytes()==b'ram '+public,'changed SSH key')
        result=sp.run(['ssh','-F','/dev/null','-oBatchMode=yes','-oIdentitiesOnly=yes',
                       '-oHostKeyAlias=ram','-oStrictHostKeyChecking=yes',f'-oUserKnownHostsFile={path}',
                       '-i',WORK/'vm-client','-p',str(ssh),'lab@'+LOCAL,'id','-u'],
                      stdin=sp.DEVNULL,capture_output=True,timeout=6)
        require(result.returncode==0 and result.stdout==b'1000\n','SSH command failed')
        print(interface, due, 'HTTP and pinned SSH PASS',flush=True)
        if len(ports)==9:
            from honey_pc import trial
            trial(LOCAL,http,ssh,ports[7 if interface=='usb' else 8],WORK/'vm-client',path,boot,key)


def command(src, trace, ports):
    lab.build.PERF_KERNEL=WORK/'Image'
    sta.vm.QEMU=WORK/'qemu/bin/qemu-system-aarch64'
    require(sha(src/INITRD)==(src/'public.sha256').read_text(),'VM fixture drift')
    cmd,net,ip=lab.command(src,trace,ports)
    cmd[cmd.index('-initrd')+1]=src/INITRD
    for i,option in enumerate(cmd):
        if str(option).startswith('user,id='):
            prefix=option.rsplit('-',1)[1].rsplit(':',1)[0]
            extra=[(ports[4],8081),(ports[5],2222)]
            if 'id=lan,' in option:
                option=option.replace('restrict=on','restrict=off')
                extra=[(ports[6],8081)]
            if len(ports)==9:
                extra.append((ports[8 if 'id=lan,' in option else 7],18080))
            cmd[i]=option+''.join(f',hostfwd=tcp:{LOCAL}:{p}-{prefix}:{guest}' for p,guest in extra)
    require('-drive' not in cmd and '-blockdev' not in cmd,'disk attached')
    return cmd,net,ip


def run(src, folder, fault, *, duration=None):
    require(os.readlink('/proc/self/ns/net')!=os.environ['OUTER_NET'] and
            [n for i,n in socket.if_nameindex()]==['lo'],'isolated loopback required')
    console=folder/'console.log'
    trace=folder/'lan.pcap'
    honey=fault=='honey'
    ports=[lab.listen_port() for _ in range(9 if honey else 7)]
    cmd,net,ip=command(src,trace,ports)
    value=dict(sta.config(src),lan_plan=net,variant='BV21',study='BV2-RAM-SYSTEMD-30M',duration=1800)
    if ARMED:
        require(fault in ('normal','between','hung','blocked','http','start','miss'),'unknown armed case')
        cmd[cmd.index('-smp')+1]='8'
        cmd+=['-append',fault,'-trace','enable=arm_psci_call,file='+str(folder/'psci.log')]
        value.update(study=station.ARMED_STUDY,duration=300 if fault=='blocked' else 1800)
    if duration is not None:
        require(ARMED and fault=='normal' and duration in (300,3600),'unexpected VM duration')
        value['duration']=duration
    seconds=value['duration']
    if honey:
        from honey_ram import STUDY
        value['study']=STUDY
    ctx,cert=station.tls_context(value)
    now=probe.clock()
    bound=dict(from_ns=now,end_ns=now+145*10**9,kernel=sha(WORK/'Image'),fixture=sha(src/INITRD),network=net)
    publish(folder/'owner.json',bound)

    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, console.open('xb',buffering=0) as out:
        udp.bind((LOCAL,station.LAN_PORT))
        guest=sp.Popen(cmd,stdout=out,stderr=sp.STDOUT,stdin=sp.DEVNULL,
                       env=dict(LD_LIBRARY_PATH=str(WORK/'qemu/lib/x86_64-linux-gnu'),LANG='C'))
        try:
            if ARMED and fault=='between':
                require(guest.wait(timeout=65)==0,'early reset')
                return
            def watch():
                require(guest.poll() is None and console.stat().st_size<(1048576 if duration==3600 else 524288) and
                        probe.clock()-now<((seconds+225) if duration else 2025)*10**9,'VM stopped or expired')
                return console.read_bytes()
            def guard():
                require(probe.clock()<bound['end_ns'],'startup expired')
            def capture(_, value, boot, expected, guard, folder):
                packet,_=udp.recvfrom(165)
                station.check_packet(value,boot,packet,ip,expected)
                publish(folder/'vm-frame.json',dict(expected=expected.hex(),raw=packet.hex()))
            while not select.select([udp],[],[],.2)[0]:
                watch()
                guard()
                time.sleep(.1)
            if fault=='spent':
                prior=read(folder/'route-consumed.json')
                require(prior['virtual'] is True,'not a VM decision')
                try:
                    station.consume_route(udp,value,folder,guard,bound,virtual=True)
                except FileExistsError:
                    require(read(folder/'route-consumed.json')==prior,'decision changed')
                    return
                raise ValueError('spent decision replayed')
            allowed=station.consume_route(udp,value,folder,guard,bound,virtual=True)
            while b'SOAK VM listening' not in watch():
                guard()
                time.sleep(.1)
            with socket.create_connection((LOCAL,ports[3]),timeout=8) as client, ctx.wrap_socket(client) as tls:
                with patch.object(station,'listen',capture):
                    station.exchange(tls,udp,cert,value,folder,guard,bound,virtual=True)
            observed=station.decode(folder,value,bound,virtual=True)
            require(observed['boot']==allowed and observed['send_accepted'] and len(observed['events'])==27,
                    'station identity')
            wifi=(src/'keys/wifi.key').read_bytes()
            boot=uuid.UUID(allowed).bytes
            key=hmac.digest(wifi,b'SK02'+boot,'sha256')

            class Observer(probe.Probe):
                permit_seconds=100
                station_slots=True
                protocol=bv21.Service
                def wait_until(self, end, marker=None):
                    if marker==b'VM_USB_READY':
                        return super().wait_until(now+103*10**9,b'SOAK wire ready')
                    if marker==b'VM_STATION_READY':
                        require(self.ring.boot==boot,'different boot')
                        return
                    return super().wait_until(end,marker)
                def exchange(self,op,due):
                    reply=super().exchange(op,due)
                    if reply and op=='U':
                        self.boot=boot
                        self.protocol.retain(self)
                        if due<seconds:
                            services(folder,ports,allowed,wifi,due)
                    return reply

            observer=Observer(folder,key,ports,watch,seconds,1)
            if fault not in ('normal','honey','blocked'):
                observer.wait_until(0,b'VM_USB_READY')
                observer.exchange('A',0)
                return
            result=observer.observe()
            udp.settimeout(12)
            note,peer=udp.recvfrom(117 if ARMED else 109)
            publish(folder/'shutdown.json',dict(raw=note.hex(),source=peer[0],at=probe.clock()))
            shutdown=station.verify_shutdown(value,folder,bound,observed,virtual=True)
            replay=classify.Replay([json.loads(line) for line in observer.trace.read_bytes().splitlines()],
                                   1,permit_seconds=100,key=key)
            replay.protocol=bv21.Service
            report=replay.assess(seconds)
            bv21.validate(replay.ring.rows)
            require(report['samples']==result['samples']==seconds//30+1 and report['end']==seconds and not report['reset']
                    and shutdown['kicks']>=replay.ring.rows[-1]['kicks'],'incomplete service')
            publish(folder/'verified.json',dict(report=report,shutdown=shutdown,station=observed))
        finally:
            try:
                require(guest.wait(timeout=45 if ARMED else 32)==0,'guest failure')
                if ARMED:
                    publish(folder/'exit.json',dict(ns=probe.clock()))
                    require(not select.select([udp],[],[],0)[0],'unexpected shutdown datagram')
            finally:
                if guest.poll() is None:
                    guest.kill()
                    guest.wait()


def validate(folder,mode, *, duration=None):
    lines=(folder/'console.log').read_text(errors='replace')
    if ARMED and mode=='between':
        from armed_check import validate_armed
        return validate_armed(folder,mode,lines,duration=duration)
    ends=re.findall(r'SOAK return active=(\d) armed=(\d) rows=(\d+) ms=(\d+)',lines)
    require(len(ends)==1,'missing or repeated guardian return')
    active,armed,rows,end=map(int,ends[0])
    feeds=[tuple(map(int,k)) for k in re.findall(r'RAM feed (\d+) (\d+) (\d+)',lines)]
    for i,(step,now,sample) in enumerate(feeds):
        require(step==i and 0<=now-sample<5000 and now<end,'feed without health')
        if i:
            require(0<now-feeds[i-1][1]<15000 and sample>feeds[i-1][2],'stale or duplicate feed')
    if ARMED:
        from armed_check import validate_armed
        return validate_armed(folder,mode,lines,duration=duration)
    if mode in ('normal','honey'):
        require((active,armed,rows)==(1,0,61) and feeds and 'SOAK stopped reason=0 disarm=0' in lines
                and read(folder/'verified.json')['shutdown']['kicks']==len(feeds),'no clean disarm')
    elif mode in ('hung','network','app','proxy'):
        marker={'hung':'RAM frozen PID 1','network':'RAM lost WLAN address'}.get(
            mode,f'RAM failed honey-{mode}.service')
        require(marker in lines and lines.rfind('RAM feed')<lines.index(marker)
                and (active,armed,rows)==(1,1,1) and len(feeds)==1 and
                end-feeds[0][1]<15000 and 'disarm=0' not in lines,'armed return')
    else:
        require(not feeds and not (active or armed or rows),'unexpected service')
        if mode=='spent':
            require('BV21 route accepted' not in lines and 'SOAK wire ready' not in lines,'permit replay')
        else:
            marker={'missing':'RAM stop ram-root','unit':'RAM broken unit','full':'RAM full tmpfs',
                    'quota':'RAM full hdlogs'}[mode]
            require(marker in lines and 'SOAK wire ready' in lines,'wrong startup failure')
            if mode=='quota':
                require('RAM routed EPERM x4' in lines and 'RAM full hdstore' in lines
                        and 'Failed to start honey-app.service' in lines,'unexpected quota failure')
    print('VM',mode,'PASS',len(feeds),'feeds, return at',end,'ms',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    src,dest,mode=sys.argv[1:]
    run(WORK/src,WORK/dest,mode)
    validate(WORK/dest,mode)
