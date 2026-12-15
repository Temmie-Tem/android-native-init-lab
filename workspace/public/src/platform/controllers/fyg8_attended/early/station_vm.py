"""Two private TAPs. No media, external network, USB forwarding or physical radio."""
import sys,os,json,socket,time,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from build_station import require,sha,OUT,build,SRC,pin,read
import vm
import s22plus_early_station_v1 as station
from s22plus_native_records_v3 import publish,clock

def config(d):
    return dict(credentials={k:pin(d/'keys'/k) for k in ('server.crt','client.crt','client.key')},
                binding=pin(d/'keys/binding'),wifi_key=pin(d/'keys/wifi.key'))

CASES={'sent':'send-accepted','module-error':'brcmutil-start','no-interface':'interface-start',
       'no-ap':'association-start','no-dhcp':'dhcp-start','short-lease':'lease-hook','mismatch':'lease-valid',
       'no-gateway':'gateway-start','send-error':'request-start','lost-packet':'send-accepted'}

def run(q,case):
    require(__debug__ and q.resolve()==q and q.is_relative_to(OUT) and case in (*CASES,'disconnect','deny','hang')
            and os.geteuid()==0 and os.readlink('/proc/self/ns/net')!=os.environ['HOST_NETWORK']
            and os.readlink('/proc/self/ns/mnt')!=os.environ['HOST_MOUNT'],'isolated fixtures only')
    src=q/'vm'; d=q/'tests'/case;d.mkdir(mode=0o700)
    info=read(src/'build.json')
    require(info['vm'] and info['initramfs']==sha(src/'init.cpio.gz') and
            info['kernel']==sha(build.PERF_KERNEL)==build.PERF_SHA,'wrong fixture')
    vm.isolated_network()
    subprocess.run(['mount','-t','tmpfs','-o','mode=0700,nosuid,nodev','tmpfs','/run'],check=True)
    network=dict(host='192.168.73.1/24',interface='aptlan0',ifindex=socket.if_nametoindex('aptlan0'))
    value=dict(config(src),lan_plan=network)
    cmd=vm.command(src,2,build.PERF_KERNEL)
    pos=cmd.index('-drive')
    del cmd[pos:pos+4]
    # The retained kernel forces its command line. Only the VM archive gets this selector.
    from build_station import unpack,codec
    entries=unpack((src/'init.cpio.gz').read_bytes())
    entries['diag']=(('diag='+case+'\n').encode(),0o100400,0,0,0)
    image=d/'fixture.cpio.gz'
    image.write_bytes(codec().archive(entries))
    cmd[cmd.index('-initrd')+1]=image
    dhcp=['dnsmasq','--conf-file=/dev/null','--user=root','--group=root','--no-hosts','--no-resolv',
          '--no-daemon','--port=0','--interface=aptlan0','--bind-interfaces',
          '--dhcp-range=192.168.73.51,192.168.73.51,255.255.255.0,'+('120s' if case=='short-lease' else '1800s'),'--dhcp-leasefile=/run/early.leases',
          '--log-facility=-','--dhcp-broadcast','--dhcp-authoritative','--no-ping']
    ctx,cert=station.tls_context(value)
    now=clock()
    bound=dict(from_ns=now,end_ns=now+90*10**9,fixture=info['initramfs'],network=network)
    publish(d/'owner.json',bound)
    if case=='lost-packet':
        subprocess.run(['tc','qdisc','add','dev','aptlan0','clsact'],check=True)
        subprocess.run(['tc','filter','add','dev','aptlan0','ingress','protocol','ip','flower','ip_proto','udp',
                        'dst_port','48479','action','drop'],check=True)
    with (d/'dhcp.log').open('xb') as log,(d/'serial.log').open('xb') as output,station.receiver(network) as udp:
        server=subprocess.Popen(dhcp,stdout=log,stderr=log,stdin=subprocess.DEVNULL)
        guest=None
        try:
            guest=subprocess.Popen(cmd,env=dict(LD_LIBRARY_PATH=str(vm.QROOT/'usr/lib/x86_64-linux-gnu'),LANG='C'),
                                   stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT)
            def guard():
                require(clock()<bound['end_ns'],'VM expired')
                if case=='disconnect' and (d/'event-05.json').exists():raise ConnectionError
                if case=='deny' and (d/'consumed.json').exists():raise PermissionError
            while True:
                try:
                    c=socket.create_connection(('172.31.246.2',47649),timeout=1)
                    break
                except OSError:
                    if guest.poll() is not None or clock()-now>42*10**9:raise
                    time.sleep(.1)
            with c,ctx.wrap_socket(c) as tls:
                try:station.exchange(tls,udp,cert,value,d,guard,bound,virtual=True)
                except (ValueError,OSError):
                    if case in CASES:raise
            require(guest.wait(timeout=30)==0 and server.poll() is None,'guest did not terminate')
        finally:
            for p in (guest,server):
                if p and p.poll() is None:p.kill();p.wait()
    require((d/'serial.log').read_bytes().count(b'STATION_VM_RETURN status=')==1,'return missing')
    publish(d/'result.json',summarize(q,case))
    print(case,'OK')

def summarize(q,case):
    src=q/'vm';d=q/'tests'/case
    b=read(d/'owner.json')
    require(b['fixture']==sha(src/'init.cpio.gz'),'case build')
    r=dict(case=case,fixture=b['fixture'],physical=False,serial=pin(d/'serial.log'),dhcp=pin(d/'dhcp.log'))
    from build_station import unpack,codec
    entries=unpack((src/'init.cpio.gz').read_bytes())
    entries['diag']=(('diag='+case+'\n').encode(),0o100400,0,0,0)
    require((d/'fixture.cpio.gz').read_bytes()==codec().archive(entries),'unexpected VM overlay')
    serial=(d/'serial.log').read_bytes()
    require(serial.count(b'STATION_VM_RETURN status=')==1,'no PID1 return')
    if case in ('sent','lost-packet'):
        require(b'STATION_VM_RETURN status=0' in serial,'unconfirmed end')
    r.update(image=pin(d/'fixture.cpio.gz',maximum=128<<20))
    if case in CASES:
        p=station.decode(d,dict(config(src),lan_plan=b['network']),b,virtual=True)
        codes=[row['stage'] for row in p['events']]
        ok=case in ('sent','lost-packet')
        require(p['send_accepted']==ok and bool(p['packet_received'])==(case=='sent') and
                (codes[-1] if ok else codes[-2])==CASES[case] and (ok or codes[-1]=='stopped'),'unexpected progress')
        if 'lease-valid' in codes:require(b'DHCPACK(' in (d/'dhcp.log').read_bytes(),'no DHCP ACK')
        r['proof']=p
    else:
        files=sorted(d.glob('event-*.json'))
        require((d/'consumed.json').exists() and len(files)==(0 if case=='deny' else 6) and
                not (d/'finished.json').exists() and not (d/'received.json').exists(),'fault control')
        if case=='hang':require(b'STATION_VM_RETURN status=-1' in (d/'serial.log').read_bytes(),'timeout')
        r.update(prefix=[pin(p) for p in files],consumed=pin(d/'consumed.json'))
    return r

if __name__=='__main__':
    os.umask(0o077)
    run(Path(sys.argv[1]).absolute(),sys.argv[2])
