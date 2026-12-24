"""Render an isolated worker with a modeled station and the actual SD/UFS module ABI."""
import json
from pathlib import Path
import sys
from pair_build import reader,bindings
from s1 import BOARD, WORK, sp, base, only, require, SD, kbuild, shutil

out=Path(sys.argv[1]).resolve()
slot_job=sys.argv[2] in ('s3','s4-short','s4-long')
require(out.is_relative_to(WORK.parent/('diskroot5' if sys.argv[3:]==['suite'] else 'diskroot4' if slot_job else 'diskroot3')),'private fixture')
reader(out,True)
init=(BOARD/'init.c').read_text()
phase=(BOARD/'phase_peer.h').read_text()
code=init[:init.index('#include "boot.inc"')]+'''
#include <assert.h>
#include <stdatomic.h>
#include <sys/reboot.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static unsigned char apt_key[32];
static void helper(pid_t parent) {assert(getppid()==parent);}
static void acm_note(const char *s,int n){dprintf(1,"VM %s=%d\\n",s,n);}
static struct {
    uint64_t health,last_cpu,last_ping,gauge_end,lan,usb,epoch;
    _Atomic uint64_t heat_at;
    int armed,permitted,done,stopped,failed,returning,battery,peak;
    _Atomic int slot_state,slot_stop,slot_utc,slot_heat;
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
if slot_job:
    from slot_build import specialize,SLOTS
    c=specialize(out,sys.argv[2],c,True)
    if sys.argv[3:]==['connect']:
        from service_vm import ROOT
        from ipaddress import IPv4Address
        import re
        ip,=map(IPv4Address,re.findall(r'oifname "wlan0" meta skuid 0 ip daddr ([.0-9]+) udp dport 48479 ',
                                      (ROOT/'server5.l1').read_text()))
        shutil.copyfile(SLOTS/'connect.inc',out/'connect.inc')
        code=only(code,'int main(void){',f'#define FIXTURE_STATION "{ip}"\n#include "connect.inc"\nint main(void){{')
        code=only(code,'    state.epoch=now_ms();','    fake_mirror();\n    state.epoch=now_ms();')
        (out/'init.c').write_text(code)
        path=out/'session.inc'
        src=path.read_text()
        a=src.index('    if (!access("/run/s4/tree.deb"')
        b=src.index('#else',a)
        path.write_text(src[:a]+"""    child_detail->fetch=1;
    int update=run_pkg("update",output);
    child_detail->fetch=0;
    if (update!=100) return child_error("unexpected_update",update,100,53);
    dprintf(2,"TLS_REFUSED\\n");
"""+src[b:])
    if sys.argv[3:] in (['terminal'],['early'],['suite']):
        for part in ('session.inc','service.inc'):
            path=out/part
            src=path.read_text().replace('PAIR_VM','SKIP_LIVE_TEST')
            if part=='session.inc':
                src=only(src,'while (!life->slot_stop','while (life->slot_utc!=2 && !life->slot_stop')
            path.write_text(src)
        terminal=(SLOTS/'terminal.inc').read_text()
        if sys.argv[3]=='suite':
            fixture=out/'daemon.inc'
            fixture.write_text(fixture.read_text().replace('"/usr/sbin/nginx"','"/run/s4/retained-nginx"'))
            code='#define SLOT_SUITE 1\n'+code
        if (out/'server6').exists():
            code='#define SERVER6 1\n'+code
            if (out/'heat-seal').exists():
                path=out/'service.inc'
                marker='    if(checkpoint(slot,role,policy_id,&mark,SEAL))return EIO;'
                path.write_text(only(path.read_text(),marker,marker+r"""
    if(role==trial_slot){
        life->heat_at=now_ms();
        life->slot_heat=S4_CPU_DRAIN_MC;
        dprintf(1,"VM heat before publish\n");
    }"""))
            if (out/'refusal').exists():
                terminal=only(terminal,'    mkdir("/dev/pts",0755);','    return;')
                code=only(code,'    reboot(RB_POWER_OFF);',r'''    char line[300];
    FILE *banner=fopen(S6_RAM "status","r");
    assert(banner && fgets(line,sizeof line,banner) && !fclose(banner));
    assert(access(S6_RAM "operators",F_OK)<0 && access(CONTROL,F_OK)<0);
    dprintf(1,"VM BANNER %s",line);
    reboot(RB_POWER_OFF);''')
            shutil.copyfile(SLOTS/'keys_vm.inc',out/'keys_vm.inc')
            code=only(code,'int main(void){','#include "keys_vm.inc"\nint main(void){')
            if not (out/'rescue').exists():
                # A read-only rescue never restores supplemental operators.
                terminal=only(terminal,'            step++;','            vm_keys();\n            step++;')
        if (out/'banner').exists():
            code=only(code,'    dprintf(1,"VM end','''    {static char line[70000];FILE *b=fopen(S6_RAM "status","r");
     if(b && fgets(line,sizeof line,b))dprintf(1,"VM FINAL %s",line);
     if(b)fclose(b);}
    dprintf(1,"VM end''')
            terminal=only(terminal,'    life->slot_utc=2; /* The fixture\'s scheduled end. */','''    {static char line[70000];FILE *b=fopen("/slot/status","r");
     if(b && fgets(line,sizeof line,b))dprintf(1,"VM LIVE %s",line);
     if(b)fclose(b);}
    life->slot_utc=2; /* The fixture\'s scheduled end. */''')
        if (out/'web').exists():
            terminal=only(terminal,'execl("/slot-enter","slot-enter",NULL);',
                          'execl("/slot-enter","slot-enter","web",NULL);')
        if (out/'lan').exists():
            shutil.copyfile(SLOTS/'lan_vm.inc',out/'lan_vm.inc')
            code=only(code,'int main(void){','#include "lan_vm.inc"\nint main(void){')
            code=only(code,'    state.epoch=now_ms();','    vm_lan();\n    state.epoch=now_ms();')
            code=only(code,'    dprintf(1,"VM end','    vm_http(test_ip,80,0);\n    dprintf(1,"VM end')
            terminal=only(terminal,'            step++;','            vm_publish();\n            step++;')
            terminal=only(terminal,'''    life->slot_utc=2; /* The fixture's scheduled end. */''',
                   '''    if(!access("/stop",F_OK)){
        int held=vm_http(test_ip,80,2);
        assert(local_http_sockets()>=2);
        life->slot_stop=1;
        uint64_t limit=now_ms()+4000;
        while(!access(CONTROL,F_OK) && now_ms()<limit)usleep(20000);
        assert(access(CONTROL,F_OK) && !local_http_sockets());
        close(held);
        dprintf(1,"VM STOP CLOSED\\n");
    }else life->slot_utc=2;''')
        if sys.argv[3]=='suite' and (out/'resume').exists():
            terminal=only(terminal,'execl("/slot-enter","slot-enter",NULL);',
                          'execl("/slot-enter","slot-enter","resume",NULL);')
        if sys.argv[3]=='early':
            terminal=only(terminal,'life->slot_utc=2;', 'life->slot_stop=1;')
        (out/'terminal.inc').write_text(terminal)
        code=only(code,'int main(void){','#include "terminal.inc"\nint main(void){')
        code=code.replace('state.','life->')
        code=only(code,'    life->epoch=now_ms();',"""    life=mmap(NULL,sizeof state,PROT_READ|PROT_WRITE,MAP_SHARED|MAP_ANONYMOUS,-1,0);
    assert(life!=MAP_FAILED);
    life->slot_utc=1;
    life->epoch=now_ms();""")
        code=only(code,'    int status;','    interactive();\n    int status;')
        (out/'init.c').write_text(code)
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
for role in (('write',) if slot_job else ('write','cold')):
    sp.run(['aarch64-linux-gnu-gcc','-O2','-std=gnu11','-static','-Werror','-Wall','-Wno-unused-function',
            '-DPAIR_VM',*(['-DNONCE_WRITER'] if role=='write' else []),'-I',base.SRC/'native-init',
            out/'init.c','-o',out/role],check=True)
    sp.run(['file',out/role],check=True)
