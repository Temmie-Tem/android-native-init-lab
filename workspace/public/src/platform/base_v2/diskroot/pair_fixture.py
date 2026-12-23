"""Render an isolated worker with a modeled station and the actual SD/UFS module ABI."""
import json
from pathlib import Path
import sys
from pair_build import reader,bindings
from s1 import BOARD, WORK, sp, base, only, require, SD, kbuild, shutil

out=Path(sys.argv[1]).resolve()
require(out.is_relative_to(WORK.parent/'diskroot3'),'private fixture')
reader(out,True)
init=(BOARD/'init.c').read_text()
phase=(BOARD/'phase_peer.h').read_text()
code=init[:init.index('#include "boot.inc"')]+'''
#include <assert.h>
#include <sys/reboot.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static unsigned char apt_key[32];
static void helper(pid_t parent) {assert(getppid()==parent);}
static void acm_note(const char *s,int n){dprintf(1,"VM %s=%d\\n",s,n);}
static struct {
    uint64_t health,last_cpu,last_ping,gauge_end,lan,usb,epoch;
    int armed,permitted,done,stopped,failed,returning,battery,peak;
} state,*life=&state;
static int fresh(uint64_t old,uint64_t now,uint64_t limit){
    return old && now>=old && now-old<limit;
}
static uint64_t now_ms(void){
    struct timespec t;assert(!clock_gettime(CLOCK_BOOTTIME,&t));
    uint64_t ms=(uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;
    state.health=state.last_cpu=state.last_ping=state.gauge_end=state.lan=state.usb=ms;
    return ms;
}
'''
code+=phase[phase.index('static void apt_w32'):phase.index('static int apt_call_observed')]
code+=init[init.index('static int fixed_bytes'):init.index('static int address_matches')]
code+='''
#include "worker.inc"
int main(void){
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
        !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL) &&
        !mount("tmpfs","/run","tmpfs",MS_NODEV,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR); assert(tty>=0 && dup2(tty,1)==1 && dup2(tty,2)==2);
    uint8_t uuid[37];
    assert(!fixed_bytes("/proc/sys/kernel/random/boot_id",uuid,sizeof uuid));
    dprintf(1,"VM id=%.36s\\n",uuid);
    state.epoch=now_ms();
    state.armed=state.permitted=1;
    state.peak=state.battery=30000;
    pid_t p=fork();
    if(!p)s2_worker(1);
    int status;
    assert(p>0 && waitpid(p,&status,0)==p);
    dprintf(1,"VM end %d\\n",status);
    reboot(RB_POWER_OFF);
    return 1;
}
'''
(out/'init.c').write_text(code)
# In the VM only, model continuously refreshed external health.
p=out/'worker.inc'
c=only(p.read_text(),'uint64_t health=life->health,','now_ms();\n    uint64_t health=life->health,')
if sys.argv[2]=='profile':
    # QEMU's UFS LU has no transfer-size hint properties. Model both
    # values at the point where sd consumes the VPD block limits.
    sd=out/'hint-sd'
    sd.mkdir()
    for name in ('sd.c','sd.h','sd_dif.c','scsi_logging.h','scsi_priv.h','Kbuild'):
        shutil.copyfile(SD/name,sd/name)
    src=sd/'sd.c'
    src.write_text(only(src.read_text(),'if (sd_validate_min_xfer_size(sdkp))',
           'sdkp->min_xfer_blocks=1; sdkp->opt_xfer_blocks=128; if (sd_validate_min_xfer_size(sdkp))'))
    kbuild(sd)
    sp.run(['file',sd/'sd_mod.ko'],check=True)
    c=only(c,'plan.lib_ino=proof.ino=seed_ino;',r'''int minimum,optimal;
    assert(!ioctl(part_fd,BLKIOMIN,&minimum) && !ioctl(part_fd,BLKIOOPT,&optimal));
    dprintf(1,"VM hints %d %d\n",minimum,optimal);
    plan.lib_ino=proof.ino=seed_ino;''')
if sys.argv[2] in ('fast','withdrawn','guard','drain-stop','profile'):
    if sys.argv[2]=='drain-stop':
        c=only(c,'if (!service_live()) return fault(25,EPERM);',
               'life->permitted=0; if (!service_live()) return fault(25,EPERM);')
    if sys.argv[2]=='withdrawn':
        # Remove service permission after read-only acquisition, before admission.
        c=only(c,'if (phase!=L2_BEGIN || wait_epoch(45000))',
               'life->permitted=0; if (phase!=L2_BEGIN || wait_epoch(45000))')
    c=only(c,'uint64_t at=proof.epoch+offset;', 'uint64_t at=proof.epoch+(offset==30000?100:1800);')
p.write_text(c)
pins=json.loads((out/'fixture.json').read_text())
bindings(out,pins,(out/'nonce').read_bytes())
for role in ('write','cold'):
    sp.run(['aarch64-linux-gnu-gcc','-O2','-std=gnu11','-static','-Werror','-Wall','-Wno-unused-function',
            '-DPAIR_VM',*(['-DNONCE_WRITER'] if role=='write' else []),'-I',base.SRC/'native-init',
            out/'init.c','-o',out/role],check=True)
    sp.run(['file',out/role],check=True)
