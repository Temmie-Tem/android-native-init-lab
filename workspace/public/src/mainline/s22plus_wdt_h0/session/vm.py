"""Two isolated taps only. No host interface or USB, hardware watchdog or writable drive."""
import argparse
import http.client
import json
import os
import re
from pathlib import Path
import socket
import ssl
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from cryptography import x509
from cryptography.hazmat.primitives import hashes

from build import LONG, R4, session_kernel, DISK, OUT, checked, sha
from mainline.s22plus_wdt_h0 import watchdog_owner as owner

QROOT = OUT.parent / 'tools/qemu-arm64-10.2.1/root'
QEMU = QROOT / 'usr/bin/qemu-system-aarch64'


def isolated_network():
    assert os.geteuid()==0 and os.readlink('/proc/self/ns/net')!=os.environ['HOST_NETWORK']
    def ip(*args):
        subprocess.run(['ip',*args],check=True)
    assert [n for _,n in socket.if_nameindex()]==['lo']
    ip('link','set','lo','up')
    for dev,addr in [('aptlan0','192.168.73.1/24'),('vmusb0','172.31.246.1/30')]:
        ip('tuntap','add','mode','tap','name',dev)
        ip('address','add',addr,'dev',dev)
        ip('link','set',dev,'up')
    assert Path('/proc/sys/net/ipv4/ip_forward').read_text().strip()=='0'


def command(x, n, kernel):
    checked(QEMU,'15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e')
    return [QEMU,'-machine','virt,gic-version=3,virtualization=on','-cpu','cortex-a76','-smp',str(n),
            '-m','768','-nodefaults','-display','none','-monitor','none','-no-reboot','-serial','stdio',
            '-kernel',kernel,'-initrd',x/'init.cpio.gz','-device','virtio-rng-device',
            '-drive',f'if=none,id=d,file={DISK},format=raw,readonly=on',
            '-device','virtio-blk-device,drive=d,logical_block_size=4096,physical_block_size=4096',
            '-netdev','tap,id=lan,ifname=aptlan0,script=no,downscript=no',
            '-device','virtio-net-device,netdev=lan,mac=52:54:00:22:07:01',
            '-netdev','tap,id=usb,ifname=vmusb0,script=no,downscript=no',
            '-device','virtio-net-device,netdev=usb,mac=52:54:00:22:07:02']


def tls(x, folder, meta, case):
    keys=x/'keys'
    cert=x509.load_pem_x509_certificate((keys/'server.crt').read_bytes())
    meta['server_sha256']=cert.fingerprint(hashes.SHA256()).hex()
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname=False
    ctx.minimum_version=ctx.maximum_version=ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(keys/'client.crt',keys/'client.key')
    ctx.load_verify_locations(cafile=str(keys/'server.crt'))
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    end=time.monotonic()+24
    while True:
        try:
            c=socket.create_connection(('172.31.246.2',47649),timeout=2)
            break
        except OSError:
            if time.monotonic()>=end:
                raise
            time.sleep(.1)

    def event(kind, value):
        if kind=='step':
            print('step',value,flush=True)
            if case=='disconnect' and value==2:
                s.shutdown(socket.SHUT_RDWR)
            if ((case=='stop' and value==0) or (case=='loss' and value==2) or
                    (case=='service-stop' and (folder/'service-verified').is_file())):
                owner.stop(folder,'VM stop')
        if kind=='after-consume' and case=='drop':
            return 'drop'

    with c, ctx.wrap_socket(c) as s:
        s.settimeout(25)
        return owner.tls_exchange(s,folder,meta,cert,virtual=True,on_event=event)


def probe(guest,folder,case):
    end=time.monotonic()+145
    while time.monotonic()<end and guest.poll() is None:
        if b'BASE_SERVICE ' in (folder/'serial.log').read_bytes():
            break
        time.sleep(.25)
    else:
        return False
    print('service started',flush=True)
    config=json.loads((R4/'ssh.json').read_text())
    token=json.loads((R4/'service-input.json').read_text())['token'].encode()+b'\n'
    for name in ('client','known'):
        spec=config[name]
        checked(Path(spec['path']),spec['sha256'])
    web=http.client.HTTPConnection('192.168.73.51',8080,timeout=6)
    try:
        web.request('GET','/retained.txt')
        response=web.getresponse()
        body=response.read(1024)
        print('http',response.status,len(body),flush=True)
        assert response.status==200 and body==token
    finally:
        web.close()
    proc=subprocess.run(['ssh','-F','/dev/null','-i',config['client']['path'],'-p','2222',
                         '-oIdentitiesOnly=yes','-oBatchMode=yes','-oStrictHostKeyChecking=yes',
                         '-oHostKeyAlias=g0q-installed','-oUserKnownHostsFile='+config['known']['path'],
                         '-oGlobalKnownHostsFile=/dev/null','-oConnectTimeout=6','lab@192.168.73.51'],
                        capture_output=True,timeout=12)
    print('ssh',proc.returncode,len(proc.stdout),flush=True)
    if proc.returncode:
        print(proc.stderr[:160])
    assert proc.returncode==0
    uid,login,boot,content=proc.stdout.splitlines()
    assert uid==login==b'1000' and boot.decode()==json.loads((folder/'consumed.json').read_bytes())['boot']
    assert content+b'\n'==token
    (folder/'service-verified').write_text('SSH + HTTP verified\n')
    return True


def run(x,folder,case):
    isolated_network()
    folder.mkdir(mode=0o700)
    manifest=json.loads((x/'build.json').read_bytes())
    assert manifest['vm'] and not manifest['sealed']
    kernel=session_kernel(manifest)
    checked(kernel,manifest['kernel'])
    checked(x/'init.cpio.gz',manifest['initramfs'])
    key=(x/'keys/wifi.key').read_bytes()
    meta=dict(variant='SESSION',task=(x/'keys/binding').read_bytes().hex(),image=manifest['initramfs'],
              wifi=dict(network='192.168.73.0/24',local='192.168.73.1'),host_boot=owner.host_boot(),
              last_permit_ns=owner.clock()+110_000_000_000,end_ns=owner.clock()+270_000_000_000)
    if manifest.get('cpu') in LONG:
        meta.update(lan_seconds=LONG[manifest['cpu']],end_ns=owner.clock()+780_000_000_000)
    if manifest.get('panel_window'):
        meta['panel_r4']=True
    if 'idle_mode' in manifest:
        meta['idle_mode']=manifest['idle_mode']
    if 'performance' in manifest:
        meta['performance']=manifest['performance']
        meta['wifi'].update(interface='aptlan0',ifindex=socket.if_nametoindex('aptlan0'))
    t0=time.monotonic()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, (folder/'serial.log').open('xb') as log:
        udp.bind(('192.168.73.1',48479))
        udp.settimeout(.5)
        cmd=command(x,7 if case=='few' else 8,kernel)
        if manifest.get('cpu') in ('lan360','lan610'):
            # Model finite LAN latency independently of USB. Instantaneous
            # host taps can exhaust the fixed GET budget in under ten minutes.
            cmd+=['-object','filter-buffer,id=delay,netdev=lan,queue=rx,interval=5000']
        proc=subprocess.Popen(cmd,env=dict(LD_LIBRARY_PATH=str(QROOT/'usr/lib/x86_64-linux-gnu'),LANG='C'),
                              stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        try:
            # Only the VM launcher counts emulator startup towards this wait.
            station_limit=65 if manifest.get('cpu') in LONG else 42
            while time.monotonic()-t0<station_limit and proc.poll() is None:
                try:
                    packet,(ip,port)=udp.recvfrom(2048)
                    break
                except socket.timeout:
                    continue
            else:
                raise RuntimeError('no station request')
            assert ip=='192.168.73.51'
            if case=='deny':
                owner.stop(folder,'VM denial')
            decision=owner.switch_request(folder,meta,key,packet,ip,port,udp)
            print('switch',decision,flush=True)
            if case=='deny':
                assert decision=='deny'
                status='denied'
                service=False
            else:
                assert decision=='grant'
                if manifest.get('cpu') in LONG:
                    stamp=json.loads((folder/'switch-consumed.json').read_bytes())['guest_ms']
                    assert 32000<=stamp<105000
                with ThreadPoolExecutor(max_workers=1) as pool:
                    pr=pool.submit(probe,proc,folder,case) if case in ('normal','service-stop') else None
                    status=tls(x,folder,meta,case)
                    print('TLS',status,flush=True)
                    service=pr.result() if pr else False
            assert proc.wait(timeout=15)==0
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    serial=(folder/'serial.log').read_text(errors='replace')
    steps=sorted(folder.glob('step-*.json'))
    done=(folder/'done.json').exists()
    held=re.findall(r'BASE_WINDOW complete_ms=(\d+)',serial)
    if manifest.get('panel_window'):
        expected = case in ('normal','service-stop','disconnect','loss')
        assert (folder/'panel-r4.json').exists() == expected
        if expected:
            raw = bytes.fromhex(json.loads((folder/'panel-r4.json').read_bytes())['raw'])
            from panel_power import fixture
            dcs = json.loads((R4/'kernel-result.json').read_bytes())['raw_lines']['live-drain'].encode()
            assert raw == fixture(dcs,manifest.get('panel_power'))
            assert serial.count('SESSION_PANEL bytes=') == 1
            assert serial.index('BASE_CHECK stage=12 step=0 ok=1') < serial.index('SESSION_PANEL bytes=')
    if 'idle_mode' in manifest:
        assert (folder/'idle.json').is_file()==(case=='normal')
        if case=='normal':
            assert serial.count('IDLE_SAMPLE n=')==2
            assert serial.index('BASE_SERVICE ') < serial.index('IDLE_SAMPLE n=1') < serial.index('IDLE_SAMPLE n=2') < serial.index('BASE_WINDOW complete_ms=')
    if case=='normal':
        assert len(held)==1 and int(held[0])>=manifest.get('panel_window',30)*1000
        assert service and status=='completed' and len(steps)>=6 and done
        order=['BASE_CHECK stage=12 step=0 ok=1','BASE_READY before_media=1','BASE_SERVICE ',
               'BASE_WINDOW complete_ms=', 'VM_RELEASE B 0 0','BASE_DISARMED release=1','BASE_SEALED disarm_received=1']
        positions=[serial.index(m) for m in order]
        assert positions==sorted(positions)
        assert serial.count('BASE_CHECK stage=12 ')==len(steps)
        assert 'BASE_STOP' not in serial and 'BASE_CHECK stage=15 step=0 ok=1' in serial
    elif case=='service-stop':
        assert not held
        assert service and status=='stopped' and not done
        assert 'BASE_DISARMED release=0' in serial and 'VM_RELEASE B 0 0' in serial
        assert 'BASE_SEALED disarm_received=0' in serial
    else:
        assert not done and 'BASE_SERVICE ' not in serial
        expected={'deny':('denied',0,0), 'drop':('lost',1,0), 'stop':('stopped',1,1),
                  'few':('session-lost',1,1),'loss':('stopped',1,3),'disconnect':('session-lost',1,3)}
        assert (status,int((folder/'consumed.json').exists()),len(steps))==expected[case]
        if case in ('loss','disconnect'):
            assert serial.count('BASE_CHECK stage=12 ')==2
            assert 'BASE_DISARMED release=0' in serial and 'BASE_ABORT owner not active' in serial
        else:
            assert 'BASE_READY' not in serial and 'BASE_CHECK stage=12' not in serial
            assert 'BASE_CHECK stage=3 ' not in serial
    result=dict(case=case,variant='SESSION',vm=True,physical=False,watchdog='modeled',tls=status,
                service_window_ms=int(held[0]) if held else None,
                active_checks=serial.count('BASE_CHECK stage=12 '),
                disabled_verified='BASE_CHECK stage=15 step=0 ok=1' in serial,
                read_only_seal='VM_RELEASE B 0 0' in serial,
                permit_count=int((folder/'consumed.json').exists()),steps=len(steps),done=done,
                ssh_http_verified=service,guest_elapsed_wall_s=round(time.monotonic()-t0,3),
                kernel=manifest['kernel'],initramfs=manifest['initramfs'],serial_sha256=sha((folder/'serial.log').read_bytes()))
    (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('image',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('case',choices=['normal','few','deny','stop','drop','loss','disconnect','service-stop'])
    args=parser.parse_args()
    run(args.image.resolve(),args.out.resolve(),args.case)
