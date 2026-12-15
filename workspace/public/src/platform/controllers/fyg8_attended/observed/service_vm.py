"""Exercise the installed read-only Debian fixture and virtual watchdog in isolated QEMU."""
from pathlib import Path
import inspect
import os
import socket
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_observed import old,change,require
import vm
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from s22plus_observed_usb import Channels,ROLES,NAMES,pin,read

def credentials(dest):
    return {role:{k:pin(dest/'keys'/role/k) for k in NAMES} for role in ROLES}


def run(src,folder,case):
    require(__debug__ and os.geteuid()==0 and os.readlink('/proc/self/ns/net')!=os.environ['HOST_NETWORK']
            and [n for _,n in socket.if_nameindex()]==['lo'] and folder.is_relative_to(old.vm.model.PRIOR)
            and src.name=='vm' and read(src/'build.json')['vm'] is True,'isolated VM only')
    early=case in ('early','busy','under-load','meter-edge','first-byte')
    original=owner.tls_exchange
    def exchange(tls,folder,meta,cert,**kwargs):
        meta['lan_diagnostics']='stages-1'
        meta['service_observer']='SVO1'
        side=Channels(credentials(src),'vmusb0',socket.if_nametoindex('vmusb0'),
                      tls.getsockname()[0],tls.getpeername()[0])
        if case=='observe-loss':
            handler=side.worker
            def missing(role,port):
                if role!='observe':handler(role,port)
            side.worker=missing
        return original(tls,folder,meta,cert,channels=side,**kwargs)
    owner.tls_exchange=exchange
    if early:
        get=owner._fixed_web
        start=[]
        if case in ('under-load','meter-edge'):
            # VM only. Bound the guest's outstanding bytes so a very fast
            # virtual NIC cannot complete the whole body while tc starts.
            ns=dict(vars(owner))
            code=change(inspect.getsource(get),'        tcp.bind((local,0))',
                '        tcp.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,16384)\n        tcp.bind((local,0))')
            exec(compile(code,'<VM receiver with small window>','exec'),ns)
            limited=ns['_fixed_web']
        def dropping(address,local,interface,index,expected,check,**kw):
            trace=kw['trace']
            hit=False
            if not start:start.append(read(folder/'perf-start.json')['at'])
            def guard():
                nonlocal hit
                check()
                if (not hit and trace['sequence']>=8 and
                        ((case=='first-byte' and trace.get('phase')=='peer') or
                         ((case=='early' or active or (case=='busy' and owner.clock()-start[0]>27000000000))
                          and trace.get('phase')=='body' and trace['body_bytes']>=160000))):
                    require(interface=='aptlan0' and {n for _,n in socket.if_nameindex()}==
                            {'lo','vmusb0','aptlan0'},'wrong VM tap')
                    hit=True
                    for args in (['qdisc','add','dev',interface,'clsact'],
                                 ['filter','add','dev',interface,'ingress','matchall','action','drop']):
                        subprocess.run(['tc',*args],timeout=1,check=True)
            boundary={'under-load':27000000000,'meter-edge':61600000000}
            active=case in boundary and owner.clock()-start[0]>boundary[case]
            return (limited if active else get)(address,local,interface,index,expected,guard,**kw)
        owner._fixed_web=dropping
    # Keep the locked original VM harness intact. Only its full-duration
    # assertions differ for deliberately incomplete services.
    old.checked(Path(vm.__file__),'e4398f584e9107cdacf7375667ab2478c133347ef1273cd1c6ecedba42d08d81')
    fn=vm.run
    if early:
        s=inspect.getsource(fn)
        s=change(s,"assert serial.count('IDLE_SAMPLE n=')==2",
                  "assert 1<=serial.count('IDLE_SAMPLE n=')<=2 and (folder/'early-report.json').is_file()")
        s=change(s," < serial.index('IDLE_SAMPLE n=2')","")
        s=change(s,"int(held[0])>=manifest.get('panel_window',30)*1000",
                 "0<int(held[0])<manifest['panel_window']*1000")
        ns=dict(vars(vm))
        exec(compile(s,'<fixed VM harness for early return>','exec'),ns)
        fn=ns['run']
    fn(src,folder,'normal' if early or case=='observe-loss' else case)


if __name__=='__main__':
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3])
