"""Private ARM64 restore, read-only re-export and separate SysV PID 1 boot."""
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'ro'))
from vm_ro import model, require, WORK as READER
from receive import members

WORK=READER.parent/'l2export'
VM=WORK/'vm'


def manifest(path):
    return {name:data for name,*data in members(path,metadata=True)}

SERVICE=b'''#!/bin/bash
set -eu
exec </dev/null >/dev/ttyAMA0 2>&1
test "$(stat -Lc '%d:%i' /proc/1/exe)" = "$(stat -Lc '%d:%i' /sbin/init)"
test -s /var/lib/dpkg/status
test "$(cat /sys/class/block/vda/ro)" = 1
echo RESTORED_DEBIAN_PID1
/sbin/poweroff -f
'''


def command(init,disks,log):
    q=model.vm.retained_qemu()
    model.vm.KERNEL=VM/'Image'
    cmd=model.vm.command(q,init,disks[0],'normal')
    cmd[cmd.index('-m')+1]='1280'
    cmd[cmd.index('-serial')+1]='file:'+str(log)
    del cmd[cmd.index('-drive'):cmd.index('-drive')+4]
    for i,path in reversed(list(enumerate(disks))):
        # 512-byte sectors for the tar streams, 4K for the UFS model.
        block=4096 if len(disks)==1 or i==1 else 512
        cmd+=['-drive',f'if=none,id=d{i},file={path},format=raw,readonly={"off" if i else "on"}',
              '-device',f'virtio-blk-device,drive=d{i},logical_block_size={block},physical_block_size={block}']
    return (['flock','-w','3600',model.LOCK,'timeout','-k','5','300',*cmd,'-nodefaults','-audio','none'],
            dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C'))


def image(path,blobs):
    dirs={'dev','proc','sys','run','root','archiver/native'}
    for name in blobs:
        dirs.update(str(p) for p in Path(name).parents if p!=Path('.'))
    rows=[(n,0o40755,b'',0,0) for n in sorted(dirs)]
    rows.append(('dev/console',0o20600,b'',5,1))
    rows.extend((k,0o100500,v,0,0) for k,v in blobs.items())
    path.write_bytes(model.vm.archive(rows))


def run(out,name,disks,**data):
    init=out/(name+'.gz')
    blobs={'init':(VM/'restore').read_bytes(),'disk.ko':(VM/'plain/virtio_blk.ko').read_bytes(),**data}
    if 'restore' in data:
        for f in (WORK/'donor/capsule').rglob('*'):
            if f.is_file():
                blobs['archiver/'+str(f.relative_to(WORK/'donor/capsule'))]=f.read_bytes()
    image(init,blobs)
    log=out/(name+'.log')
    cmd,env=command(init,disks,log)
    sp.run(cmd,env=env,stdin=sp.DEVNULL,check=True)
    return log.read_text(errors='replace')


def restore(out,source,fixture=False):
    target=out/'restored.ext4'
    with target.open('xb') as f:
        f.truncate(model.END-model.FIRST if fixture else 1<<30)
    sp.run(['mke2fs','-qF','-t','ext4','-b','4096','-m','0','-L','S22DEBIAN','-i','65536','-I','256',
            '-e','remount-ro','-O','^orphan_file,^metadata_csum_seed,^resize_inode','-E',
            'lazy_itable_init=1,lazy_journal_init=1,nodiscard',target],check=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        back=Path(tmp)/'reexport.tar'
        with back.open('xb') as f:
            f.truncate(384<<20)
        text=run(out,'extract',[source,target] if fixture else [source,target,back],
                 **({'restore':b''} if fixture else {'restore':b'','compare':b''}))
        require('RESTORE UNMOUNTED' in text,'extraction failed')
        model.check_fs(target)
        if fixture:
            return target
        length=int(re.search(r'REEXPORT (\d+)',text)[1])
        require(0<length<=384<<20,'re-export length')
        with back.open('r+b') as f:
            f.truncate(length)
        before=manifest(source)
        require(before==manifest(back),'restored content or metadata differs')
        print('restored',len(before),'members, 0 differences, fsck clean',flush=True)
    text=run(out,'boot',[target],service=SERVICE,inittab=b'id:2:initdefault:\nr2:2:once:@/run/service\n')
    require('RESTORED_DEBIAN_PID1' in text,'no restored init')
    print('restored Debian PID 1, read-only disk')
    return target


if __name__=='__main__':
    os.umask(0o077)
    source=Path(sys.argv[1]).resolve(strict=True)
    require(source.is_relative_to(WORK) and source.name=='files.tar','private archive only')
    out=source.parent
    fixture=sys.argv[2:]==['fixture']
    if not fixture and (out/'restored.ext4').exists():
        out=Path(tempfile.mkdtemp(dir=out,prefix='recheck-'))
    restore(out,source,fixture)
