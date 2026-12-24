"""Offline guest with station2 USB, PM8150 and a private VM-only NCM peer."""
from pathlib import Path
import importlib.util
import json
import contextlib
import os
import re
import shutil
import socket
import subprocess as sp
import sys
import time
import ramdisk as r

d,c,here,y = r.d,r.c,r.here,r.y
m = r.station
case = sys.argv[2]
o = d/('vm-'+case)
o.mkdir(exist_ok=True)
class virt:
    BASE, GUARD = 0x9F200000, 32
    ENV = dict(os.environ, LD_LIBRARY_PATH=str(m/'qemu/lib/x86_64-linux-gnu'))

    @staticmethod
    def qemu():
        return [m/'qemu/bin/qemu-system-aarch64', '-machine', 'virt,dtb-randomness=off', '-cpu',
                'cortex-a57','-m','2048M','-nodefaults','-nic','none','-display','none','-monitor','none']


fixture = r.station/('usb-'+(case if case in ('no-enumeration','wet','no-udc','stuck') else 'login'))
dt = o/'virt.dtb'
shutil.copyfile(fixture/'virt.dtb',dt)
def put(*args):
    sp.run(['fdtput',*args],check=True)
heap = '/reserved-memory/camera_mem_region'
put('-c',dt,heap)
for prop in ('size','alignment'):
    put('-tu',dt,heap,prop,'0',str(2<<20))
put('-tu',dt,heap,'rbin_size',str(800<<20))
put(dt,heap,'ion,recyclable')
if case == 'hot-lost':
    put(dt,'/','lab,late-hot')
    put(dt,'/','lab,lost-write')
if case in ('missing','hot','throttle','p-readback','p-changed','mismatch','never','boot-hot','p-entry-off','bw-fail','l3-fail','bad-row','stuck-freq','high-row','invalid','glitch'):
    put(dt,'/','lab,'+case)
if case in ('lost-write','write-fail','no-pon'):
    put(dt,'/','lab,boot-hot')
    if case=='no-pon':
        path=(here/'tests/pon-model.inc').read_text().split('expected = of_find_node_by_path("')[1].split('"')[0]
        put('-ts',dt,path,'status','disabled')
    else:
        put(dt,'/','lab,'+case)
loads = [(m/'seed.ram',virt.BASE-virt.GUARD)]
if case!='no-udc':
    addr = [('reg', '0x52000000'), ('db', '0x54000000')]
    assert len(addr)==2
    loads += [(fixture/('regs.bin' if k=='reg' else 'db.bin'),int(a,16)) for k,a in addr]

login = case in ('lan','absent','unit','wifi-fail')
extras = {}
def add(name,v,mode=0o700):
    extras[name]=(v if isinstance(v,bytes) else v.encode(),0o100000|mode,0,0,0)
if case not in ('no-enumeration','wet','no-udc','stuck'):
    peer = (here/'tests/peer.c').read_text().replace('htons(22)','htons(id==2 ? 8081 : 2222)')
    action={'init-hang':1,'freeze':2,'crash':3}.get(case,4)
    add('action',str(action))
    peer = peer.replace('int main(void)', (here/'tests/fault.inc').read_text()+'\nint main(void)')
    hook = '(void)witness; if (!fork()) { fixture_fault(); _exit(0); }'
    if case != 'init-hang':
        hook = 'if (!fork()) witness();\n    ' + hook
    peer = peer.replace('if (!fork()) witness();',hook)
    if case=='lan':
        # Route the already isolated virtual cable through the WLAN admission
        # branch after an absent-radio boot. No host addresses or radios.
        pc = int(re.search(r'WIFI_PC (\d+)U',(c/'peers.h').read_text())[1])
        host = str(r.ipaddress.IPv4Address(pc))
        server = str(r.ipaddress.IPv4Address((pc&~255) | (2 if pc%256!=2 else 3)))
        assert 0 < pc%256 < 255
        peer=peer.replace('HOST_IP','"'+host+'"').replace('DEVICE_IP','"'+server+'"')
        peer=peer.replace('0xfffffffc','0xffffff00')
        cmd = ('set -e; export PATH=/usr/bin:/bin; ip link set usb0 down; '
               'ip link set usb0 name wlan0; ip addr flush dev wlan0; '
               f'ip addr add {server}/24 dev wlan0; ip link set wlan0 up; echo VM_LAN_READY')
        peer=peer.replace('REQUIRE(waitpid(child,&status,0)==child);',
                          'REQUIRE(waitpid(child,&status,0)==child); REQUIRE(!system("'+cmd+'"));')
    # A source outside the PC binding must not reach either listener.
    peer=peer.replace('    REQUIRE(connect(s, (void *)&server, sizeof(server)) == 0);', """    if (id>=3) {
        struct sockaddr_in alternate = {.sin_family=AF_INET};
        REQUIRE(inet_pton(AF_INET, HOST_IP, &alternate.sin_addr)==1);
        alternate.sin_addr.s_addr ^= htonl(8);
        if (id==3) {
            struct ifreq alias = {0};
            snprintf(alias.ifr_name,sizeof alias.ifr_name,"%.10s:1",name);
            memcpy(&alias.ifr_addr,&alternate,sizeof alternate);
            REQUIRE(ioctl(s,SIOCSIFADDR,&alias)==0);
        }
        REQUIRE(!bind(s,(void *)&alternate,sizeof(alternate)));
        server.sin_port=htons(id==3 ? 2222 : 8081);
        REQUIRE(fcntl(s,F_SETFL,O_NONBLOCK)==0);
        REQUIRE(connect(s,(void *)&server,sizeof(server))<0 && errno==EINPROGRESS);
        struct pollfd test={s,POLLOUT,0};
        REQUIRE(poll(&test,1,1400)==0);
        REQUIRE(write(port,"denied",6)==6);
        _exit(0);
    }
    REQUIRE(connect(s, (void *)&server, sizeof(server)) == 0);""")
    if case=='lan':
        peer=peer.replace('HOST_IP','"'+host+'"')
    (o/'peer.c').write_text(peer)
    sp.run(['aarch64-linux-gnu-gcc','-static','-s','-Os','-Wall','-Wextra','-Werror','-I',c,o/'peer.c','-o',o/'peer'],check=True)
    add('lab-host',(o/'peer').read_bytes())
    if login:
        add('channels','4')
if case=='unit':
    add('etc/systemd/system/resident-http.service','[Unit]\nDefaultDependencies=no\n[Service]\nType=oneshot\nExecStart=/bin/sh -c "exit 23"\n')
if case=='wifi-fail':
    add('usr/bin/stage','#!/bin/sh\nexit 27\n')
if case=='radio':
    # Only the synthetic station profile is exposed to the virtual radio.
    add('etc/station.conf',(r.station/'endpoint/synthetic.conf').read_bytes(),0o600)
    observer = """        sleep(12);
        REQUIRE(!system("grep -qx join /run/station-state && echo VM_JOIN_ENTERED; "
                        "grep -q '^BSS ' /run/scan && echo VM_BSS; "
                        "grep -q '^wpa_state=' /run/link && echo VM_SUPPLICANT; exit 0"));"""
    (o/'peer.c').write_text(peer.replace('        sleep(3);',observer))
    sp.run(['aarch64-linux-gnu-gcc','-static','-s','-Os','-Wall','-Wextra','-Werror','-I',c,o/'peer.c','-o',o/'peer'],check=True)
    add('lab-host',(o/'peer').read_bytes())
rd = c/'initrd.gz'
if extras:
    new = o/'vm.rd'
    new.write_bytes(rd.read_bytes()+r.gzip.compress(r.archive(extras),mtime=0))
    rd = new
log = o/'console.log'
log.write_bytes(b'')
cmd = ['timeout','-k','4','105',*virt.qemu(),'-no-reboot','-serial','file:'+str(log),
       '-kernel',d/'obj-model/arch/arm64/boot/Image','-dtb',dt,'-initrd',rd,
       '-append','console=ttyAMA0 cpuidle.off=1 rdinit=/init systemd.log_target=console']
for path,addr in loads:
    cmd += ['-device',f'loader,file={path},addr={addr:#x},force-raw=on']
if login:
    cmd += ['-device','virtio-serial-device']
    for i in range(1,5):
        cmd+=['-chardev',f'socket,id=s{i},path=ch{i},server=on,wait=off','-device',f'virtserialport,chardev=s{i},name=ncm{i},nr={i}']
elif case!='radio':
    cmd+=['-icount','shift=2,sleep=off']

def exercise(guest):
    until = time.monotonic()+48
    while time.monotonic()<until and guest.poll() is None:
        observed = log.read_bytes()
        if (b'H0_CHANNEL 4' in observed and b'resident-ssh.service' in observed
                and (case!='lan' or b'VM_LAN_READY' in observed)):
            break
        time.sleep(.2)
    if case=='lan':
        # The lease exercise completes after sshd starts. Use the existing
        # guest readiness budget for both events, including on busy hosts.
        for marker in (b'H0_CHANNEL 4',b'resident-ssh.service',b'VM_LAN_READY'):
            if marker not in log.read_bytes():
                raise AssertionError(f'check={marker.decode()} value=absent limit=present-within-48s')
    else:
        time.sleep(6)
    script='id -u; cat /proc/1/comm; test ! -r /etc/station.conf && test ! -r /etc/ssh/host && test ! -w /sys/kernel/y2q_power && echo protected; status'
    with (o/'ssh.out').open('wb') as out,(o/'ssh.err').open('wb') as err:
        sp.run(['ssh','-F','/dev/null','-T','-o','ProxyCommand=nc -U ch1','-o','HostKeyAlias=y2q-ram',
                '-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','UserKnownHostsFile='+str(d/'keys/known_hosts'),
                '-o','GlobalKnownHostsFile=/dev/null','-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','BatchMode=yes',
                '-o','PreferredAuthentications=publickey','-o','ConnectTimeout=12','-i',d/'keys/client','lab@y2q-ram',script],
                stdin=sp.DEVNULL,stdout=out,stderr=err,cwd=o,timeout=24,check=True)
    if case!='unit':
        os.chdir(o)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(6)
            sock.connect('ch2')
            sock.sendall(b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n')
            data=b''
            while not data.endswith(b'resident-ok\n') and len(data)<4096:
                part=sock.recv(4096)
                if not part: break
                data+=part
            assert data.startswith((b'HTTP/1.1 200',b'HTTP/1.0 200')) and data.endswith(b'resident-ok\n')
            (o/'http.out').write_bytes(data)
        for i in (3,4):
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(5)
                sock.connect(f'ch{i}')
                sock.sendall(b'x')
                assert sock.recv(6)==b'denied'
        (o/'denied').write_text('SSH and HTTP alternate source timed out\n')

@contextlib.contextmanager
def endpoint():
    if case!='radio':
        yield
        return
    data = dict(r.read(sp.check_output(['zstd','-dc',c/'initrd.gz'])))
    for name,suffix in [('firmware','.bin'),('clm','.clm_blob')]:
        (o/name).write_bytes(data['usr/lib/firmware/brcm/brcmfmac4375-pcie'+suffix][0])
    cmd[cmd.index('-machine')+1]+=',memory-backend=mem'
    dev={'driver':'vfio-user-pci','socket':{'path':'ep','type':'unix'},'bus':'rp','addr':'0'}
    cmd.extend(['-object','memory-backend-memfd,id=mem,size=2048M,share=on',
                '-device','pcie-root-port,id=rp,bus=pcie.0,addr=1,chassis=1','-device',json.dumps(dev)])
    env=dict(os.environ,WIFI_H0_SIGNAL='pin',WIFI_H0_CAUSE='level')
    args=['timeout','-k','2','110',r.station/'endpoint/peer','ep','negative-clean',o/'firmware',r.station/'endpoint/frame',o/'clm']
    with (o/'endpoint.log').open('wb') as log, sp.Popen(args,cwd=o,env=env,stdout=log,stderr=sp.STDOUT) as ep:
        try:
            for _ in range(100):
                if (o/'ep').exists(): break
                assert ep.poll() is None
                time.sleep(.02)
            yield
        finally:
            if ep.poll() is None:
                ep.terminate()
                ep.wait(timeout=5)
            (o/'ep').unlink(missing_ok=True)

with endpoint(), (o/'qemu.log').open('wb') as err, sp.Popen(cmd,env=virt.ENV,stdin=sp.DEVNULL,stdout=err,stderr=err,cwd=o) as guest:
    try:
        if case=='radio':
            until = time.monotonic()+65
            while b'VM_STATION_TOOLS' not in log.read_bytes():
                assert guest.poll() is None and time.monotonic()<until
                time.sleep(.2)
            assert all(token in log.read_bytes() for token in (b'VM_JOIN_ENTERED',b'VM_BSS',b'VM_SUPPLICANT'))
        elif login:
            exercise(guest)
            assert (o/'ssh.out').read_bytes().startswith(b'1000\nsystemd\nprotected\n')
        else:
            if case in ('hot-lost','lost-write','write-fail','no-pon'):
                end=time.monotonic()+36
                while b'physical recovery required' not in log.read_bytes():
                    assert guest.poll() is None and time.monotonic()<end
                    time.sleep(.1)
                time.sleep(1)
                assert guest.poll() is None
            else:
                assert guest.wait(timeout=113)==0
    finally:
        if guest.poll() is None:
            guest.terminate()
            guest.wait(timeout=8)
        if rd.parent==o:
            rd.unlink()
print(case,'complete')
