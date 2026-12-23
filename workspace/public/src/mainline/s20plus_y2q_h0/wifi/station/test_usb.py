"""USB witness and timer tests on the packaged guest plus the NCM peer overlay."""
from pathlib import Path
import os,sys,re,subprocess as sp,json
from build_station import X,V,PINS,recipe,read,base
import vm

def exercise(d,o,guest):
    # Keep the same pinned client, trust file and VM-only transport as RC0.
    s=(V/'ssh_test.py').read_text().split('    before = run(1,')[0]
    s+='''    assert run(1,"id -u").strip()==b"1000"
    run(2,"test ! -r /etc/station.conf && test ! -r /etc/host && test ! -r /run/kernel.log && test ! -r /dev/kmsg && test ! -w /sys/kernel/y2q_station")
    run(3,"grep ' /tmp tmpfs ' /proc/mounts >/dev/null && echo scratch >/tmp/probe")
    assert run(4,"cat /tmp/probe").strip()==b"scratch"
    assert run(5,"wifi temp").strip()==b"sensors=0"
    assert run(6,"wifi join || :").strip()==b"rejected"
    assert run(7,"wifi scan || :").strip()==b"rejected"
'''
    if o.name=='usb-combined':
        s=s[:s.index('    assert run(6,')]+'''    assert run(6,"wifi attach").strip()==b"attach ok code=0"
    result=run(7,"wifi scan && wifi off")
    assert b"scan ok count=1 " in result and result.endswith(b"off ok code=0"+bytes([10]))
'''
    ns={}
    exec(compile(s,'ssh fixture','exec'),ns)
    ns['exercise'](d,o,guest)
    (o/'ssh.json').write_text(json.dumps(dict(lab=True,tmpfs=True,privacy=True,order=True)))

def run(d,case):
    o=d/('usb-'+case)
    o.mkdir(exist_ok=case=='combined')
    login=case in ('login','combined')
    pair,_=vm.boot.verify_package(d)
    read(d/'usb-model-kernel/.config',PINS['model'][1])
    dt,loads=vm.fixture(o,case)
    rd=d/'candidate/initrd.gz'
    if case not in vm.RETURN:
        peer=d/'peer'
        rows=[]
        if login:
            (o/'channels').write_text('7')
            rows.append(f'file /channels {o}/channels 0400 0 0')
        elif case in ('hang','failed','late'):
            if case=='hang':
                sp.run(['fdtput',dt,'/','lab,station-hang'],check=True)
            src=(X/'peer.c').read_text().replace('if (!fork()) witness();','''if (!fork()) witness();
    if (!fork()) {
        for(int i=0;i<200 && access("/run/station",F_OK);i++) usleep(100000);
        REQUIRE(!setgid(1000) && !setuid(1000));
        sleep(DELAY);
        execl("/bin/wifi", "wifi", "attach", NULL);
        _exit(1);
    }'''.replace('DELAY','420' if case=='late' else '1'))
            (o/'peer.c').write_text(src)
            peer=o/'peer'
            sp.run(['aarch64-linux-gnu-gcc','-static','-Os','-s','-I',d/'candidate',o/'peer.c','-o',peer],check=True)
        rows.append(f'file /lab-host {peer} 0700 0 0')
        manifest=o/'vm.list'
        manifest.write_text('\n'.join(rows)+'\n')
        full=o/'vm.gz'
        full.write_bytes(rd.read_bytes()+recipe(d,d).archive(manifest))
        rd=full
    log=o/'console.log'
    cmd=['timeout','-k','4','145',*vm.usb.vm.qemu(),'-no-reboot','-serial','file:'+str(log),
         '-kernel',d/'usb-model-kernel/arch/arm64/boot/Image','-dtb',dt,'-initrd',rd,
         '-append','console=ttyAMA0 cpuidle.off=1 rdinit=/init']
    for path,addr in loads:
        cmd+=['-device',f'loader,file={path},addr={addr:#x},force-raw=on']
    if login:
        cmd+=['-device','virtio-serial-device']
        for i in range(1,8):
            cmd+=['-chardev',f'socket,id=s{i},path=ch{i},server=on,wait=off',
                  '-device',f'virtserialport,chardev=s{i},name=ncm{i},nr={i}']
    else:
        cmd+=['-icount','shift=2,sleep=off']
    with (o/'qemu.log').open('wb') as err, sp.Popen(cmd,cwd=o,stdin=sp.DEVNULL,stdout=err,
                                                    stderr=err,env=vm.usb.vm.ENV) as guest:
        try:
            if login:
                exercise(d,o,guest)
            else:
                assert guest.wait(timeout=152)==0
        finally:
            if guest.poll() is None:
                guest.terminate()
                guest.wait(timeout=8)
            if rd.parent==o:
                rd.unlink()
    raw=log.read_bytes()
    assert not any(x in raw for x in (b'WARNING:',b'Kernel panic',b'Oops:',b'H0_ERROR',b'Y2Q_MAIL unexpected'))
    if login:return
    ts,=re.findall(rb'\[\s*([\d.]+)\] Y2Q_MODEL write 88f 2b',raw)
    assert raw.count(b'Y2Q_MODEL write ')==raw.count(b'Restarting system')==1
    assert abs(float(ts)-vm.RETURN.get(case,552))<.2
    assert (b'station mappings retained' in raw)==(case in ('hang','failed'))
    assert raw.count(b'Y2Q_MAIL trigger 6')==int(case not in ('already','wet','no-udc','stuck'))
    if case not in vm.RETURN:
        block,=re.findall(rb'H0_ACM 00 480 (.*?)H0_ACM_END',raw,re.S)
        lines=block.splitlines()
        assert len(lines)>=3 and len(set(lines))==1 and len(lines[0])+1<=512
        assert lines[0].startswith(b'S20PLUS_Y2Q_MAINLINE_V1 id='+pair['nonce'].encode()+b' pid=1 timer=1 ')
        state={'hang':b'attach failed code=124','failed':b'attach failed code=11'}.get(case,b'idle')
        assert lines[0].endswith(b' Y2Q_RC0 '+state)
        if case=='late':assert b'rejected' in raw
    print(case,ts.decode(),flush=True)
if __name__=='__main__':
    os.umask(0o077)
    d=Path(sys.argv[1]).resolve(strict=True)
    assert __debug__ and d.parent==base.loader.PRIVATE/'analysis'
    for c in sys.argv[2:]:
        run(d,c)
