"""Zero-write integration on the actual ACM kernel and the prior L2 disk model."""
import errno
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import storage_vm as model
WORK = model.HOME.parent/"l2ro"
MOD, BOARD, SRC, DONOR = WORK/"ufs", WORK/"board", HERE.parents[3], WORK/"donor"
require = model.require
only = model.vm.replace

def kbuild(folder):
    sp.run(["make","-s","-j3","-C",WORK/"src",f"O={WORK}/kbuild",f"M={folder}",
            "ARCH=arm64","CROSS_COMPILE=aarch64-linux-gnu-","modules"],check=True)

DATA = {'usr/lib/os-release': b'ID=debian\n', 'var/lib/dpkg/status': b'Package: dpkg\nStatus: install ok installed\n',
        'usr/bin/dpkg': b'fixture-system-binary\n'}


def build(out):
    mod=out/'driver'
    mod.mkdir()
    for n in ('policy.h','backup_cdb.h'):
        shutil.copyfile(MOD/n,mod/n)
    shutil.copyfile(HERE/'virt_ro.inc',mod/'virt_ro.inc')
    pure=(MOD/'g0q_ufs_gate.h').read_text().split('#ifdef __KERNEL__')[0]+'#endif\n'
    (mod/'pure.h').write_text(pure)
    code=(DONOR/'virtio_blk.c').read_text()
    code=only(code, 'static int virtblk_add_req(', '#include "virt_ro.inc"\nstatic int virtblk_add_req(')
    code=only(code, 'return virtqueue_add_sgs(', 'if (!ro_allow(vbr)) return -EIO;\n\treturn virtqueue_add_sgs(')
    code=only(code, 'err = device_add_disk(', 'set_disk_ro(vblk->disk,1);\n\terr = device_add_disk(')
    (mod/'g0q_ml030.c').write_text(code)
    (mod/'Makefile').write_text('obj-m := g0q_ml030.o\n')
    kbuild(mod)
    # Replace only the board adapter, kmsg sink and boot setup. Run the same
    # observer, gate decoder, mount and commitment code with no service keys.
    init=(BOARD/'init.c').read_text()
    phase=(BOARD/'phase_peer.h').read_text()
    code=init[:init.index('#include "boot.inc"')]+'''
#include <assert.h>
#include <sys/reboot.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static uint64_t now_ms(void){
    struct timespec t;assert(!clock_gettime(CLOCK_BOOTTIME,&t));
    return (uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}
static void acm_note(const char *s,int n){dprintf(1,"BV2 %s=%d\\n",s,n);}
'''
    code+=phase[phase.index('static void apt_w32'):phase.index('static void apt_mac')]
    code+=init[init.index('static int fixed_bytes'):init.index('static void mark(')].split('#ifdef')[0]
    code+=(BOARD/'observe.inc').read_text().replace('open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW)','dup(1)')
    code+='''
int main(void){
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
        !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR); assert(tty>=0 && dup2(tty,1)==1);
    uint8_t field[32]={0};
    int rc=ro_observe(field);
    struct ro_result result={0};
    assert(ro_counts(&result));
    dprintf(1,"RO end %d %u %u %u\\n",rc,result.counters[0],result.counters[1],result.counters[2]);
    reboot(RB_POWER_OFF);
    return 1;
}
'''
    (out/'init.c').write_text(code)
    sp.run(['aarch64-linux-gnu-gcc','-O2','-std=gnu11','-static','-Werror','-Wall','-Wno-unused-function',
            '-DRO_VM','-I',BOARD,'-I',SRC/'native-init',out/'init.c','-o',out/'init'],check=True)
    sp.run(['file',out/'init',mod/'g0q_ml030.ko'],check=True)


def disk(out):
    base,pins=model.fixture(out)
    fs=out/'clean.ext4'
    for path in ['usr','usr/bin','usr/lib','etc','var/lib/dpkg']:
        model.debug(fs,'mkdir /'+path,True)
    for path,data in DATA.items():
        (out/'content').write_bytes(data)
        model.debug(fs,f'write {out}/content /{path}',True)
    model.debug(fs,'symlink /etc/os-release ../usr/lib/os-release',True)
    model.check_fs(fs)
    model.extent_copy(fs,base,0,model.END-model.FIRST,model.FIRST)
    ram=[(n,stat.S_IFDIR|0o755,b'',0,0) for n in ('dev','proc','sys','run')]
    ram.append(('dev/console',stat.S_IFCHR|0o600,b'',5,1))
    for name,content in [('init',(out/'init').read_bytes()),('g0q_ml030.ko',(out/'driver/g0q_ml030.ko').read_bytes()),
                         ('l2.uuid',pins['uuid']),('l2.gpt',pins['pair'])]:
        ram.append((name,stat.S_IFREG|0o500,content,0,0))
    (out/'init.cpio.gz').write_bytes(model.vm.archive(ram))
    return base,pins


def test(out,base,pins,name,expected):
    orig=out/(name+'.input')
    model.clone(base,orig)
    if name in ('disk-guid','moved','guid','name','backup-crc'):
        model.edit_table(orig,name)
    elif name in ('dirty','journal','bad-super'):
        if name=='dirty':
            fs=out/'dirty.ext4'
            model.clone(out/'clean.ext4',fs)
            model.debug(fs,'feature needs_recovery',True)
            model.extent_copy(fs,orig,0,4096,model.FIRST)
            require(model.first(orig)[1120]&4,'no RECOVER bit')
        else:
            offset=4096*int.from_bytes(pins['journal'],'little')+31 if name=='journal' else 2047
            with orig.open('r+b') as f:
                pos=model.FIRST+offset
                os.pwrite(f.fileno(),bytes([os.pread(f.fileno(),1,pos)[0]^1]),pos)
    elif name=='missing':
        fs=out/'missing.ext4'
        model.clone(out/'clean.ext4',fs)
        model.debug(fs,'rm /var/lib/dpkg/status',True)
        model.extent_copy(fs,orig,0,model.END-model.FIRST,model.FIRST)
    img=out/(name+'.raw')
    model.clone(orig,img)
    q=model.vm.retained_qemu()
    model.vm.KERNEL=WORK/'kernel'
    cmd=model.vm.command(q,out/'init.cpio.gz',img,'normal')
    i=cmd.index('-drive')+1
    cmd[i]=only(cmd[i],'readonly=on','cache=writeback')
    log=out/(name+'.log')
    with log.open('xb') as f:
        sp.run(['flock','-w','3600',model.LOCK,'timeout','-k','3','55',*cmd,'-nodefaults','-audio','none'],
               env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C'),
               stdin=sp.DEVNULL,stdout=f,stderr=sp.STDOUT,timeout=3670,check=True)
    model.compare(orig,img,True)
    text=log.read_text()
    rc,muts,reads,rejected=map(int,re.findall(r'RO end (.*)',text)[0].split())
    print(name,rc,muts,reads,rejected,flush=True)
    require(rc==expected and reads and not muts and not rejected, name)
    field=bytes.fromhex(re.findall(r'L2 signed-field=(\w+)',text)[0])
    release=int(rc in (0,errno.ENOENT))
    require(struct.unpack('>2sBBIHHHH',field[:16])==(b'R1',rc,release,reads,0,0,0,0),'signed counters')
    values=[bytes.fromhex(re.findall('L2 '+k+r'=(\w+)',text)[0]) for k in ('fs','os-release','dpkg-status','dpkg')]
    body=struct.pack('<8I',rc,release,0,reads,0,0,0,0)+b''.join(values)
    require(hashlib.sha256(bytes(32)+body).digest()[:16]==field[16:],'ACM commitment')
    if not rc:
        require(values[1:]==[hashlib.sha256(d).digest() for d in DATA.values()],'fixed file hashes')


if __name__=='__main__':
    os.umask(0o077)
    out=Path(tempfile.mkdtemp(dir=WORK,prefix='vm-'))
    print(out,flush=True)
    build(out)
    base,pins=disk(out)
    for name in ('ok','dirty','journal','bad-super','moved','disk-guid','guid','name','backup-crc','missing'):
        test(out,base,pins,name,0 if name=='ok' else errno.ENOENT if name=='missing' else
             errno.EUCLEAN if name in ('dirty','journal','bad-super') else errno.ESTALE)
