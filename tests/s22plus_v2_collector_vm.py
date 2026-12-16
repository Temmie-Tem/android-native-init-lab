"""Isolated ARM64 controls for the USB1 host collector. No handset adapter.

Run with python3 -I -B tests/s22plus_v2_collector_vm.py <new-run-name> <mode>.
The parent enters new user, PID, network and mount namespaces. The child has
only the two VM taps. No physical privileges, device identity or grant input.
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'workspace/public/src'
OUT = ROOT / 'workspace/private/outputs'
STUDY = OUT / 's22plus-v2-bridge-qualification-20261216/02'
ARTIFACT = 'af5404c3dca327fbef5ab3725b00629701c219e3e07fca93732ba554743efe7e'
RESULTS = OUT / 's22plus-v2-bridge-collector-h0-20261216'
sys.path.insert(0, str(SRC / 'platform/controllers/fyg8_attended/bridge'))
import bridge_vm as fixtures
from bridge_vm import owner, vm, require, read, pin
from s22plus_native_records_v3 import publish
import s22plus_mainline_access_v1 as access
import s22plus_v2_service_start as startup
from mainline.s22plus_root_handoff_h0 import apt_release_owner, m4_collect


def run(dest, mode):
    require(__debug__ and os.geteuid() == 0 and sys.flags.isolated and
            all(os.readlink('/proc/self/ns/'+k) != os.environ[v] for k,v in
                [('net','HOST_NETWORK'),('mnt','HOST_MOUNT'),('pid','HOST_PID_NS')])
            and [n for _,n in socket.if_nameindex()] == ['lo'], 'isolated H0 only')
    src = STUDY / 'build/vm'
    info = read(src/'build.json')
    require(info['vm'] is True and not info['sealed'] and
            info['initramfs'] == ARTIFACT,
            'unrecognized VM image')
    vm.checked(src/'init.cpio.gz', ARTIFACT)
    kernel = vm.session_kernel(info)
    vm.checked(kernel,info['kernel'])
    require(dest.parent == RESULTS and dest.resolve()==dest, 'private output only')
    dest.mkdir(mode=0o700,parents=True)
    server = fixtures.setup_vm(mode,src,dest)
    live = []
    folder = dest/owner.FOLDER
    network = {'host_ip':'172.31.246.1','device_ip':'172.31.246.2'}
    endpoint = {'interface':'vmusb0'}
    tasks = []
    log = []
    start = time.monotonic()
    def record(name):
        row = dict(name=name,seconds=round(time.monotonic()-start,4))
        log.append(row)
        print(name,row['seconds'],flush=True)
    def boot():
        name = 'guest-%d.log' % (1+len(live))
        with (dest/name).open('xb') as f:
            guest = subprocess.Popen(vm.command(src,8,kernel),stdin=subprocess.DEVNULL,
                stdout=f,stderr=subprocess.STDOUT,env=dict(LANG='C',LD_LIBRARY_PATH=str(vm.QROOT/'usr/lib/x86_64-linux-gnu')))
        live.append(guest)
        record(name)
    def guard():
        require(time.monotonic()-start<340,'fixture timeout')
        if (mode=='reentry' and len(live)==1 and live[0].poll() is not None and
                (folder/'session-lost.json').exists()):
            require(live[0].returncode==0,'first guest failed')
            boot()  # separate cold guest without a second collector
        if len(live)==2 and live[1].poll() is not None and not tasks:
            tasks.append(live[1].returncode)
            record('second guest exit')
    def wait_for_guest(net,manifest,deadline,check):
        # These guests expose a TAP, not the physical NCM enumeration event.
        while time.monotonic()-start < 36:
            check()
            require(live[0].poll() is None,'guest exited before endpoint')
            time.sleep(.15)
        record('VM endpoint')
        return endpoint
    def vm_meta(root,**kw):
        require(root==folder and kw['value'] is value,'wrong VM owner')
        meta=dict(host_boot=owner.host_boot(),variant='SESSION',task=owner.keys(value)[1].hex(),
                  image=ARTIFACT,station_start='USB1',usb_observer='W3U1-32',lan_seconds=180,
                  service_observer='SVO1',lan_diagnostics='stages-1',idle_mode='deep',
                  panel_r4=True,performance='current',wifi=dict(local='192.168.73.1',network='192.168.73.0/24',
                  interface='aptlan0',ifindex=socket.if_nametoindex('aptlan0'),port=owner.WIFI_PORT),
                  server_sha256=kw['cert'].fingerprint(vm.hashes.SHA256()).hex(),
                  from_ns=epoch,last_permit_ns=epoch+owner.PERMIT_WINDOW,end_ns=epoch+owner.SERVICE_END)
        publish(folder/'vm-meta.json',meta)
        return meta
    def report(path,data):
        receipt = publish(path,data)
        if mode=='timeout' and path.name=='start-05.json':
            require(set(dict(socket.if_nameindex()).values())=={'lo','aptlan0','vmusb0'},'unexpected interface')
            subprocess.run(['tc','qdisc','add','dev','vmusb0','root','netem','loss','100%'],check=True)
            record('drop outgoing USB')
        return receipt
    original = owner.tls_exchange
    def exchange(tls,root,meta,cert,*,channels):
        require(tls.gettimeout()==25 and tls.getpeername()[0]==network['device_ip'],'transport differs')
        def event(kind,step):
            if mode=='reentry' and kind=='step' and step==2:
                record('disconnect control')
                tls.shutdown(socket.SHUT_RDWR)
        return original(tls,root,meta,cert,virtual=True,channels=channels,on_event=event)
    try:
        epoch = owner.clock()
        boot()
        keys = src/'keys'
        value = dict(network=network,ap=dict(sha256=ARTIFACT),service_observer='SVO1',
                     observed_keys=fixtures.credentials(src),wifi_key=pin(keys/'wifi.key'),
                     binding=pin(keys/'binding'),credentials={k:pin(keys/k) for k in fixtures.NAMES})
        adapter = SimpleNamespace(configuration=lambda req:{'mainline_access':{}})
        # Only substitute physical inputs, enrollment and the final hardware
        # decoder. No real artifact, task, proof, permission or backend is used.
        with contextlib.ExitStack() as stack:
            for obj,name,impl in [
                (owner,'variant_of',lambda v:'SESSION'),
                (apt_release_owner,'binding',lambda *a:({},{})),
                (owner,'open_owner',vm_meta),
                (m4_collect,'wait_endpoint',wait_for_guest),
                (access,'configure',lambda *a,**k:endpoint),
                (access,'capture_endpoint',lambda *a:endpoint),
                (access,'endpoint',lambda *a:endpoint),
                (access,'cleanup',lambda *a:record('network cleanup requested')),
                (startup,'publish',report),(owner,'tls_exchange',exchange),
                (owner,'proof',lambda *a:record('decoder reached'))]:
                stack.enter_context(patch.object(obj,name,impl))
            try:
                owner.collect(adapter,{},value,dest,guard)
            except TimeoutError:
                if mode!='timeout':
                    raise
                record('collector timeout')
        for guest in live:
            require(guest.wait(timeout=110)==0,'guest did not return')
        require(server.poll() is None,'DHCP stopped')
        summary=read(folder/'listener-summary.json')
        require(summary['stopped'] and not summary['errors'],'listener still running or failed')
        stages=len(list(folder.glob('start-[0-9]*.json')))
        stamps=[]
        for k in range(len(live)):
            data=(dest/f'guest-{k+1}.log').read_bytes()
            marks=re.findall(rb'VM_GUARD intercepted ms=(\d+)',data)
            require(len(marks)==1 and b'BASE_SERVICE ' not in data,'wrong VM return')
            stamps.append(int(marks[0]))
        times={row['name']:row['seconds'] for row in log}
        require(sum(r['name']=='network cleanup requested' for r in log)==1,'missing or duplicate cleanup')
        if mode=='timeout':
            delay=times['collector timeout']-times['drop outgoing USB']
            require(24.9<=delay<28 and len(live)==1 and stages==6 and not summary['packets'] and
                    not (folder/'consumed.json').exists() and not (folder/'switch-consumed.json').exists()
                    and 'decoder reached' not in times,'early timeout failure')
        else:
            delay=(summary['at']-read(folder/'session-lost.json')['at'])/1e9
            require(240<=delay<244 and tasks==[0] and len(live)==2 and stages==28 and
                    read(folder/'exchange.json')['outcome']=='session-lost' and
                    summary['answered']==summary['packets']==1 and (folder/'consumed.json').exists()
                    and not list(folder.glob('switch-*-denied.json')) and
                    120000<=stamps[1]<140000 and 'decoder reached' in times,'re-entry wait mismatch')
        result=dict(physical=False,authority=False,vm_image=ARTIFACT,mode=mode,stage_count=stages,
                    listener_requests=summary['packets'],guard_ms=stamps,wait_s=round(delay,4),
                    trace=log,collector=hashlib.sha256(Path(owner.__file__).read_bytes()).hexdigest())
        publish(dest/'result.json',result)
        print(json.dumps(result))
    finally:
        for p in [*live,server]:
            if p.poll() is None:
                p.kill()
                p.wait()


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('mode',choices=('timeout','reentry'))
    args=parser.parse_args()
    require(re.fullmatch('[a-z0-9][a-z0-9-]{0,48}',args.name) is not None,'new output name required')
    if os.environ.get('COLLECTOR_VM')=='child':
        run(RESULTS/args.name,args.mode)
    else:
        env=dict(os.environ,COLLECTOR_VM='child',HOST_NETWORK=os.readlink('/proc/self/ns/net'),
                 HOST_PID_NS=os.readlink('/proc/self/ns/pid'),HOST_MOUNT=os.readlink('/proc/self/ns/mnt'))
        subprocess.run(['unshare','--user','--map-root-user','--mount','--net','--pid','--fork',
                        '--kill-child','--mount-proc',sys.executable,'-I','-B',str(Path(__file__).resolve()),
                        args.name,args.mode],env=env,check=True)
