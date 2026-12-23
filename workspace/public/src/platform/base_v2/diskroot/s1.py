"""FYG8 S1. Offline only. Start in an empty private diskroot directory."""
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
L2 = BASE/'l2'
sys.path[:0] = [str(BASE/'resident_ram'), str(L2/'ro'), str(L2)]
import server4 as s
from server4 import sk, sha, base, prev, pin, publish, require, INITRD
from server4_thermal import compile_case
import server4_thermal
from build_ro import MOD, WORK as RO, only, kbuild

LAB = base.LAB
PRIVATE = LAB/'workspace/private'
MEDIA = PRIVATE/"l2"
HONEY = LAB.parent/'android-native-init-lab-honey/workspace/private'
STORE = LAB.parent/'android-native-init-lab-l2store/workspace/private'
WORK = base.WORK = PRIVATE/'diskroot'
BOARD = WORK/'board-final'
DEST = PRIVATE/'outputs/diskroot-s1'
DONOR = HONEY/'outputs/server4'
SOURCE=LAB.parent/'android-native-init-lab-acm/workspace/private/outputs/acm/src'
SD=WORK/'sd'

def sd_module():
    # server4 retained SCSI but omitted its disk upper layer.
    SD.mkdir(exist_ok=True)
    for name,digest in {
        'sd.c':'c5b311837a5193158c81aee879e229527b575fb2b6faef8e92dadaa8b87b4fa2',
        'sd_dif.c':'c8aecf88d0b72221e05e6d6681a1bd6ef7b9961cf04bdb11642e477883513320',
        'sd.h':'6696308f864d300d1cef1597fc87486e788e7202821324ea4170eed322d173e4',
        'scsi_priv.h':'115f3a840f1ef12eaf294f2bcd412e25d61187fb141efb5d6cd6de0a6f71814f',
        'scsi_logging.h':'f75cb9e7b342bfeb7549d374e68af1b480f0d721f678b2f12aaf5cb54038a4f4'
    }.items():
        shutil.copyfile(SOURCE/'drivers/scsi'/name,SD/name)
        require(sha(SD/name)==digest,name)
    (SD/'Kbuild').write_text('obj-m := sd_mod.o\nsd_mod-y := sd.o sd_dif.o\n')
    kbuild(SD)
    sp.run(['file',SD/'sd_mod.ko'],check=True)

KERNEL = '13268266c3ea8d1780d7a45256c9864ed83091a2108445cee89378144e3d9e62'
TREE = '5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb'
def pair():
    from struct import unpack_from
    a,b=[(MEDIA/(n+'-proposed.bin')).read_bytes() for n in ('primary-six','backup-nine')]
    require(len(a)==6*4096 and len(b)==9*4096 and
            hashlib.sha256(a).hexdigest()=='23c956672132ef42709a7e3c76ebcdb4900c3e9c453dc077c52046409b4327e4' and
            hashlib.sha256(b).hexdigest()=='cd59cb9e07c3a7c6dd5940f72912d7e36e7ea4b11f1c455d2eed451376c36a4a' and
            unpack_from('<QQ',a,8192+40*128+32)==(12115456,62305023),'wrong partition map')
    return a+b



def prepare():
    import build_ro
    for src, dst in [(STORE/'l2ro'/n, RO/n) for n in ('src','kbuild','donor')] + [
            (HONEY/'scratch/ram30/support', WORK/'support'),
            (HONEY/'outputs/s22plus_magisk_root_boot_only', PRIVATE/'outputs/s22plus_magisk_root_boot_only'),
            *((HONEY/'tools'/n, PRIVATE/'tools'/n) for n in ('lz4','magisk-v30.7','qemu-arm64-10.2.1'))]:
        if not dst.exists():
            shutil.copytree(src,dst,symlinks=True)
    MEDIA.mkdir(exist_ok=True)
    for n in ('primary-six','backup-nine'):
        path = n+'-proposed.bin'
        if not (MEDIA/path).exists(): shutil.copyfile(STORE/'l2'/path,MEDIA/path)
    pair()
    MOD.mkdir(exist_ok=True)
    build_ro.module()
    sd_module()
    require(sha(DONOR/'boot.img')=='6590207f61f07771499dd6c0e59adaaad8929f4263b5a05a0502e4a717dc307c'
            and sha(DONOR/'delivery.json')=='28e4873964230ce98229c5fface8490e1d239df8d011e7e669c6adec9b0910e8',
            'run 22 donor')
    raw = (DONOR/'boot.img').read_bytes()
    for name,start,size,digest in [('Image',49152,44308992,KERNEL),('dtb',44359680,142705,TREE),
            ('donor.zst',44503040,21093516,'ab45e1e91f2f5898de152c24a0b366175fe0dad12f3c9cbe33fed09350e02118')]:
        p=WORK/name
        p.write_bytes(raw[start:start+size])
        require(sha(p)==digest,name)
    image=(WORK/'Image').read_bytes()
    cfg=zlib.decompress(image[image.index(b'IKCFG_ST')+8:],31)
    require(hashlib.sha256(cfg).hexdigest()==s.CONFIG and b'CONFIG_SCSI_UFSHCD is not set' in cfg,
            'kernel configuration')
    k=WORK/'kernel-build'
    (k/'include/config').mkdir(parents=True,exist_ok=True)
    (k/'.config').write_bytes(cfg)
    shutil.copyfile(RO/'kbuild/include/config/kernel.release',k/'include/config/kernel.release')
    print('module config delta', sorted(set(cfg.splitlines())-set((RO/'kbuild/.config').read_bytes().splitlines())))
    shutil.copyfile(HONEY/'scratch/ram30/board/transport',WORK/'transport')


def reader(out, vm=False):
    # Share the proved read-only probe, including its bounded child, with the
    # PCI model. No nonce writer is linked in S1.
    mount=(L2/'mount.inc').read_text().split('static int l2_nonce(')[0]
    (out/'identity.inc').write_text(mount.replace('../../../native-init/',''))
    shutil.copyfile(HERE/'census.inc',out/'census.inc')
    shutil.copyfile(HERE/'worker.inc',out/'worker.inc')
    c=(L2/'ro/observe.inc').read_text()
    c=only(c,'uint8_t hash[3][32];','uint8_t hash[3][32], map[32];\n    uint64_t available,lib;')
    c=only(c,'static int ro_files(', '#include "census.inc"\nstatic int ro_files(')
    c=only(c,'r->blocks=v.f_blocks;', '''r->available=v.f_bavail;
    int error=census_dir(root,dev,r);
    if(error)return error;
    r->blocks=v.f_blocks;''')
    c=c[:c.index('/* Inspection has')] + c[c.index('static int ro_probe'):]
    c=only(c,'mkdir(RO_DIR,0700)', '''mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NOEXEC,"size=64k,mode=0700")||
       mkdir(RO_DIR,0700)''')
    c=only(c,'int mod=open("/g0q_ml030.ko",','''int sd=open("/sd_mod.ko",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(sd<0||syscall(SYS_finit_module,sd,"",0)||close(sd))return ENXIO;
    int mod=open("/g0q_ml030.ko",''')
    c=only(c,'if((rc=ro_clean(part,plan.uuid,before)))return rc;',
           'if((rc=census_map(part,&plan,before)))return rc;\n    memcpy(r->map,before,32);')
    c=only(c,'ro_clean(part,plan.uuid,after)','census_map(part,&plan,after)')
    c=c[:c.index('/* Legacy STA1')]+'static int ro_observe(void)\n'+c[c.index('{\n    struct ro_result r='):]
    c=only(c,'#ifndef L2_DEFERRED\n    if(end>95000)end=95000;\n#endif','')
    c=c[:c.index('    ro_hex("fs"')]+'''
    /* Domain separated, tied to the actual boot and fresh image key. */
    _Static_assert(sizeof r==208,"census layout");
    uint8_t data[8+37+sizeof r]="S1REPORT", mac[32];
    if(fixed_bytes("/proc/sys/kernel/random/boot_id",data+8,37) ||
       fixed_bytes("/wifi.key",apt_key,32))return EIO;
    memcpy(data+45,&r,sizeof r);
    apt_mac(data,sizeof data,mac);
    for(unsigned i=0;i<sizeof r;i+=32){
        char label[16];
        snprintf(label,sizeof label,"s1-%u",i/32);
        ro_hex(label,((uint8_t *)&r)+i,sizeof r-i<32?sizeof r-i:32);
    }
    ro_hex("s1-mac",mac,32);
    return r.status;
}
'''
    if vm:
        c=only(c,'open("/dev/kmsg",O_WRONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW)','dup(1)')
        c=only(c,'int rc=ro_dev("/sys/class/block/vda41/dev",', '''for(int i=0;i<500 && access("/dev/sda41",F_OK);i++)usleep(10000);
    int whole=open("/dev/sda",O_RDONLY),ro=1;
    if(whole<0||ioctl(whole,BLKROSET,&ro)||close(whole))return EIO;
    int rc=ro_dev("/sys/class/block/sda41/dev",''')
    (out/'observe.inc').write_text(c)


def board():
    ram=sk.unpack(gzip.compress(base.unpack_initrd(WORK/'donor.zst'),mtime=0))
    # Reproduce the exact server4 PID 1, including the 65 C trip and diagnostics.
    src=s.ARM/'board-final'
    server4_thermal.CAP=WORK
    server4_thermal.WORK=s.ARM
    compile_case('board-final')
    require((BOARD/'init').read_bytes()==ram['init'][0],'run 22 init reproduction')
    reader(BOARD)
    p=BOARD/'board_live.inc'
    c=only(p.read_text(),'static int sk02(void)', '#include "worker.inc"\nstatic int sk02(void)')
    p.write_text(only(c,'    pid_t battery=fork();','''    pid_t census=fork();
    if (!census) s1_worker(parent);
    if (census<0) acm_note("s1-fork-error",errno);
    pid_t battery=fork();'''))
    base.compile_init(BOARD,1800,[f'-fmacro-prefix-map={BOARD}={src}'])
    keys=WORK/'keys'
    prev.credentials(keys)
    old=prev.read(DONOR/'delivery.json')
    old.update(credentials={k:pin(keys/k) for k in old['credentials']},wifi_key=pin(keys/'wifi.key'))
    publish(WORK/'delivery.json',old)
    (WORK/'board-client.pub').write_bytes(ram['debian/etc/ssh/lab.pub'][0])
    for name in s.three.REPLACED:
        ram[name]=((keys/Path(name).name).read_bytes(),*ram[name][1:])
    ram['init']=((BOARD/'init').read_bytes(),*ram['init'][1:])
    driver=MOD/'g0q_ml030.ko'
    require(not any(x in sp.check_output(['aarch64-linux-gnu-nm',driver]) for x in
                    (b'__param_window',b'g0q_gate_write_window',b'ufshcd_pci_probe')), 'wrong module')
    for name,data in [('l2.gpt',pair()),('l2.uuid',(RO/'uuid').read_bytes()),
                      ('sd_mod.ko',(SD/'sd_mod.ko').read_bytes()),(driver.name,driver.read_bytes())]:
        require(name not in ram,'duplicate member')
        ram[name]=(data,0o100400,0,0,0)
    require(all((keys/'client.key').read_bytes() not in v[0] for v in ram.values()),'private client key')
    prev.emit(BOARD,ram,(keys/'binding').read_bytes())
    require(sk.unpack((BOARD/'init.cpio.gz').read_bytes())==ram,'archive changed')


if __name__=='__main__':
    os.umask(0o077)
    WORK.mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(WORK),DEBUGINFOD_URLS='',GIT_OPTIONAL_LOCKS='0')
    if sys.argv[1]=='prepare': prepare()
    elif sys.argv[1]=='board': board()
    else: raise ValueError('prepare or board')
