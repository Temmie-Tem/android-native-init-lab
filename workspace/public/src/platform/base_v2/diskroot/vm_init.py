"""Use the same S1 probe and HMAC with disposable keys on virt."""
from s1 import BOARD, WORK, base, sp, reader

out=WORK/'probe'
out.mkdir(exist_ok=True)
reader(out,True)
init=(BOARD/'init.c').read_text()
phase=(BOARD/'phase_peer.h').read_text()
code=init[:init.index('#include "boot.inc"')]+'''
#include <assert.h>
#include <sys/klog.h>
#include <sys/reboot.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static uint64_t now_ms(void){
    struct timespec t;assert(!clock_gettime(CLOCK_BOOTTIME,&t));
    return (uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}
static void acm_note(const char *s,int n){dprintf(1,"BV2 %s=%d\\n",s,n);}
static uint8_t apt_key[32];
'''
code+=phase[phase.index('static void apt_w32'):phase.index('static int apt_call_observed')]
code+=init[init.index('static int fixed_bytes'):init.index('static int address_matches')]
code+='''
#include "observe.inc"
int main(void){
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
        !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL) &&
        !mount("tmpfs","/run","tmpfs",MS_NODEV,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR); assert(tty>=0 && dup2(tty,1)==1);
    uint8_t uuid[37];
    assert(!fixed_bytes("/proc/sys/kernel/random/boot_id",uuid,sizeof uuid));
    dprintf(1,"VM id=%.36s\\n",uuid);
    int rc=ro_observe();
    static char buf[1<<20];int n=klogctl(3,buf,sizeof buf);if(n>0)assert(write(1,buf,n)==n);
    dprintf(1,"RO end %d\\n",rc);
    reboot(RB_POWER_OFF);
    return 1;
}
'''
(out/'init.c').write_text(code)
sp.run(['aarch64-linux-gnu-gcc','-O2','-std=gnu11','-static','-Werror','-Wall','-Wno-unused-function',
        '-DRO_VM','-I',base.SRC/'native-init',out/'init.c','-o',out/'init'],check=True)
sp.run(['file',out/'init'],check=True)
