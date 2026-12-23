"""Private virt PCIe. No phone, host network, storage devices or home profile."""
import os,sys,time,json,gzip,subprocess as sp
from pathlib import Path
from assets import assets,here
os.umask(0o077)
d,h,j=map(lambda s:Path(s).resolve(),sys.argv[1:4])
q=Path('workspace/private/tools/qemu-arm64-10.2.1/root').resolve()
def prepare():
    virt=d/'endpoint/virt.dtb'
    sp.run(['timeout','-k','2','8',q/'usr/bin/qemu-system-aarch64','-nodefaults','-machine',
            f'virt,gic-version=3,dumpdtb={virt}','-cpu','cortex-a76','-m','768M','-smp','2',
            '-display','none','-monitor','none','-nic','none'],
           env=dict(os.environ,LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu')),check=True)
    sp.run(['fdtput','-ts',virt,'/','compatible','samsung,y2q','linux,dummy-virt'],check=True)
    c=d/'candidate'
    b=d.parent/'s20plus-y2q-fdt-d0-20261123/busybox'
    rows=['dir . 0755 0 0']+[f'dir /{n} 0755 0 0' for n in 'dev sys proc run bin lib etc tmp'.split()]
    rows+=['nod /dev/console 0600 0 0 c 5 1',f'file /init {here}/model.sh 0700 0 0',f'file /bin/busybox {b} 0755 0 0']
    for n in ['sh','cat','grep','wc','head','ls','stat']:rows.append(f'slink /bin/{n} busybox 0777 0 0')
    for f in (c/'ramfs/lib').iterdir(): rows.append(f'file /lib/{f.name} {f} 0755 0 0')
    sp.run(['aarch64-linux-gnu-gcc','-static','-Os','-s',here/'stop.c','-o',d/'endpoint/stop'],check=True)
    rows.append(f'file /stop {d}/endpoint/stop 0700 0 0')
    sp.run(['aarch64-linux-gnu-gcc','-static','-Os','-s',here/'lab.c','-o',d/'endpoint/lab'],check=True)
    rows += [f'file /lab {d}/endpoint/lab 0700 0 0', f'file /bin/wifi {c}/ramfs/wifi 0755 0 0',
             f'file /bin/stage {here}/stage 0700 0 0','slink /bin/dmesg busybox 0777 0 0']
    # Inert, synthetic test profile only. No customer network in this fixture.
    import secrets
    fake=d/'endpoint/synthetic.conf'
    fake.write_bytes(b'ctrl_interface=/run/wpa_supplicant\ncountry=KR\nupdate_config=0\np2p_disabled=1\nnetwork={\nssid='+
                     secrets.token_hex(16).encode()+b'\npsk='+secrets.token_hex(32).encode()+
                     b'\nproto=RSN\nkey_mgmt=WPA-PSK\npairwise=CCMP\n}\n')
    rows.append(f'file /etc/station.conf {fake} 0600 0 0')
    # Disposable RFC 5737 test subnet, encoded only inside the private VM.
    from ipaddress import IPv4Address
    lease=d/'endpoint/fixture.env'
    lease.write_text("export ip="+str(IPv4Address(0xc0000202))+" router="+str(IPv4Address(0xc0000201))+" mask=24 interface=wlan0\n")
    rows+=[f'file /fixture.env {lease} 0600 0 0', f'file /bin/lease {here}/lease 0700 0 0']
    rows+=assets(d,h,j)
    p=d/'endpoint/model.list'
    p.write_text('\n'.join(rows)+'\n')
    rd=sp.check_output([d/'reference/gen_init_cpio','-t','0',p])
    (d/'endpoint/rd.gz').write_bytes(gzip.compress(rd,2,mtime=0))
def one(case):
    kernel=d.with_name(d.name.replace("station2-","station-")) if case=="run12" else d
    o=d/('test-'+case);o.mkdir(exist_ok=True)
    so=o/'ep'
    so.unlink(missing_ok=True)
    args=['timeout','-k','2','125',d/'endpoint/peer','ep',case,j/'bcmdhd_sta.bin_b1',d/'endpoint/frame',j/'bcmdhd_clm.blob']
    env=dict(os.environ,WIFI_H0_SIGNAL='pin',WIFI_H0_CAUSE='level')
    with (o/'endpoint.log').open('wb') as el, (o/'console').open('wb') as log:
        ep=sp.Popen(args,cwd=o,env=env,stdout=el,stderr=sp.STDOUT)
        try:
            for i in range(100):
                if so.exists():break
                if ep.poll()!=None:raise RuntimeError('peer start')
                time.sleep(.02)
            dev={'driver':'vfio-user-pci','socket':{'path':'ep','type':'unix'},'bus':'rp','addr':'0'}
            base=['-nodefaults','-machine','virt,gic-version=3,memory-backend=mem','-object','memory-backend-memfd,id=mem,size=768M,share=on','-cpu','cortex-a76','-m','768M','-smp','2',
                  '-display','none','-serial','stdio','-monitor','none','-nic','none','-no-reboot',
                  '-device','pcie-root-port,id=rp,bus=pcie.0,addr=1,chassis=1','-device',json.dumps(dev)]
            if case in ('zero','offfail'):
                sp.run(["cp",d/"endpoint/virt.dtb",o/"zero.dtb"],check=True)
                sp.run(["fdtput","-p",o/"zero.dtb","/","lab,zero-replies" if case=="zero" else "lab,off-fail"],check=True)
            args=['timeout','-k','2','115',q/'usr/bin/qemu-system-aarch64',*base,'-dtb',o/"zero.dtb" if case in ("zero","offfail") else d/"endpoint/virt.dtb",'-kernel',kernel/'usb-model-kernel/arch/arm64/boot/Image',
                  '-initrd',d/'endpoint/rd.gz','-append','console=ttyAMA0 rdinit=/init '+case]
            result=sp.run(args,cwd=o,stdout=log,stderr=sp.STDOUT,env=dict(os.environ,LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu')))
            result.check_returncode()
            print(case,result.returncode,flush=True)
        finally:
            try:ep.wait(timeout=1)
            except sp.TimeoutExpired:
                ep.terminate()
                ep.wait(timeout=5)
            so.unlink(missing_ok=True)
for what in sys.argv[4:]:
    if what=='prepare':prepare()
    else:one(what)
