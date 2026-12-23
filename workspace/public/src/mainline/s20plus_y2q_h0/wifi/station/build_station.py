"""Private, offline y2q station build. Use setup, init, kernel and package in order.
Arguments: destination, phase, B, run-10, run-4, retained station fixture, IYC2 assets.
Before init, place the private delivery JSON path (no newline) in destination/pc-source.
Its lan_plan.host field binds the single optional WLAN SSH peer.
"""
from pathlib import Path
import argparse,sys,subprocess as sp,os,shutil,hashlib
import assets,board,host
HERE=Path(__file__).resolve().parent
V=HERE.parent/'rc0-ssh'
sys.path.insert(0,str(V))
import build_rc0 as base
from build_rc0 import X,read,local_adapter
BOARD='cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4'
COMPOSE='7c720c02f83fa7477a46b2ad04f72cf903d6e86f0f7f0b5f10ba68ec39ece7d7'
OLD='1446b9f5f640d61fbeeddfc527d47e4088256b5d9cf024a9ca76f31c0a8e0b2a'
PINS={
    'board':(base.PINS['board'][0],'4b265dae7e90f49874e2df5d635c1868ecb96db6744b063d9fbe5762c27ea168',7536640),
    'model':(base.PINS['model'][0],'d3ec5b6feca36168af7bf876d1ec9cb9d8038352b22b8958be8835287c7190d5',8388608),
}

def setup(d,b,z):
    base.setup(d,b,z)
    (d/'logs').mkdir()
    board.board(d/'candidate/board.dtb')
    read(d/'candidate/board.dtb',BOARD)
    read(d/'reference/compose.c',OLD)
    base.patch(d/'reference',(HERE/'pools.patch').read_bytes())
    read(d/'reference/compose.c',COMPOSE)
    for mode in PINS:
        model=mode=='model'
        src,obj=base.recipe(d,b).paths(d,mode)
        obj.joinpath('.config').write_bytes(read(z/obj.relative_to(d)/'.config',base.PINS[mode][1]))
        for patch in sorted((HERE/'patches').glob('*.patch')):
            base.patch(src,patch.read_bytes())
        base.patch(src,(HERE/"reset.patch").read_bytes())
        host.host(src,model)
        if model:
            host.mock_dma(src)
    sp.run(['bash',HERE/'configure.sh',d],check=True)

def stage(c):
    read(c/'board.dtb',BOARD)
    for name in ('record.patch','latch.patch'):
        if name=='latch.patch':
            shutil.copyfile(X/'service.h',c/'service.h')
        sp.run(['patch','--batch','-F0','-p1'],cwd=c,input=(V/name).read_bytes(),check=True)
    s=(c/'service.h').read_text()
    k='        chown("/dev/kmsg", 0, 1000) || chmod("/dev/kmsg", 0440) ||'
    assert s.count(k)==1
    s=s.replace(k,'        chmod("/dev/kmsg", 0400) ||')
    s=s.replace('    execve(args[0], args, env);','''    if (fork() == 0) {
        char *helper[] = {"/bin/wifi", "broker", NULL};
        execve(helper[0], helper, env);
        _exit(122);
    }
    execve(args[0], args, env);''')
    s=s.replace('"-p", DEVICE_IP', '"-l", "usb0", "-p", DEVICE_IP')
    (c/'service.h').write_text(s)
    shutil.copyfile(HERE/'log.h',c/'log.h')
    sp.run(['aarch64-linux-gnu-gcc','-Os','-static','-s','-Wall','-Werror','-Wextra',
            HERE/'wifi.c','-o',c/'ramfs/wifi'],check=True)

def recipe(d,run4):
    # Reuse the RC0 package format and return slot. Bind the new composer separately.
    build=local_adapter(V/'build_rc0.py','922ba1aae01bc3ac723ef79638cd29a9fad7f4c8728b5bf80aad0ab7354a7a9b',[
        ("    mod = local_adapter(path, pin, edits, dict(stage=stage))",
         "    edits.append(('"+OLD+"','"+COMPOSE+"'))\n    mod = local_adapter(path, pin, edits, dict(stage=stage))"),
        ('usb-ssh-rc0-h0','usb-ssh-station2-h0')],{})
    build.stage=stage
    build.PINS,build.BOARD=PINS,BOARD
    return build.recipe(d,run4)

def ramdisk(d,h,j,archive):
    def extra(c):
        return ['dir /tmp 0755 0 0',f'file /bin/wifi {c}/ramfs/wifi 0755 0 0',
                f'file /bin/stage {HERE}/stage 0700 0 0',f'file /bin/lease {HERE}/lease 0700 0 0',
                *assets.assets(d,h,j),assets.station_profile(d,h),assets.station_pc(d)]
    payload=local_adapter(X/'payload.py','eaf1b17723c764d0b063828734b754a6329e2e0866415247a8bc748c7e5edbae',[
        ('    manifest = c/"initramfs.list"','    rows += extra(c)\n    manifest = c/"initramfs.list"'),
        ('if len(data) > 4 << 20:', 'if len(data) > 12 << 20:')],dict(extra=extra))
    payload.ramdisk(d,archive)

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('phase',choices=('setup','init','kernel','package'))
    parser.add_argument('inputs',nargs=5,type=Path)
    a=parser.parse_args()
    d=a.directory.resolve()
    b,z,run4,h,j=[x.resolve(strict=True) for x in a.inputs]
    if not __debug__ or d.parent!=base.loader.PRIVATE/'analysis' or not d.name.startswith('s20plus-y2q-7-station2-'):
        parser.error('select a fresh private station build')
    os.environ['TMPDIR']=str(d/'tmp')
    if a.phase=='setup':
        setup(d,b,z)
    else:
        mod=recipe(d,run4)
        if a.phase=='init':
            assert not (d/'candidate/initrd.gz').exists()
            mod.init(d)
            ramdisk(d,h,j,mod.archive)
        else:
            getattr(mod,a.phase)(d)
