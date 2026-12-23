"""Opt-in overlay of the retained early-ACM 30 minute BV21. Host only."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[3]
sys.path[:0] = [str(HERE.parents[1]), str(SRC), str(SRC/"scripts/revalidation"),
                str(SRC/"scripts/host_tools")]
from acm_early.build_early import compile_init, only, pin, publish, read, require, sha, sk

ARMED_FINISH = os.environ.get("BV2_ARMED_FINISH") == "1"
OUT = sk.OUT/("s22plus-armed-finish-h0-20261223" if ARMED_FINISH else "s22plus-early-wdt-h0-20261223")
MAIN = sk.ROOT.parent/"android-native-init-lab"
PRIVATE = MAIN/"workspace/private"
ACM = MAIN.with_name(MAIN.name+"-acm")/"workspace/private/outputs"
KERNEL = ACM/"acm/kernel"
BOARD = ACM/"s22plus-bv2-early-fsa-board"
SEALED = PRIVATE/"outputs"/BOARD.name/"sealed"
IMAGE = "ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591"
DONORS = {
    False: (BOARD/"board02", "b088921ff9b4703f8e7c285b6c4a805e2ed54450e99c1b8758f90862976a7a7c"),
    True: (BOARD/"qualification/short02", "92fe84b6b435803444609d3d2ea42911b0737cbc7e16b06eaac29834cf0a7bb9")
}


def edit(path, *pairs):
    text = path.read_text()
    for old, new in pairs:
        text = only(text, old, new)
    path.write_text(text)


def overlay(folder):
    """Change only private generated copies. Preserve all service checks."""
    shutil.copyfile(HERE/"early_wdt.inc", folder/"early_wdt.inc")
    edit(folder/"board_guard.inc",
         ("struct life {", """struct life {
    _Atomic uint64_t progress_ms;
    _Atomic int handover;"""))
    live = folder/"board_live.inc"
    # Even in QEMU use the actual Linux watchdog, ioctls and STATUS gates.
    edit(live, ("""static int arm_watchdog(const struct meter *m)
{
#ifdef STATION_VM
    return open("/dev/null",O_WRONLY|O_CLOEXEC);
#else""", """static uint64_t last_feed;
static int arm_watchdog(void)
{"""),
         ("""        !within_limits(m,NULL)) return -1;
    int fd=open("/dev/watchdog0""", """        life->stopped || now_ms()>=105000) return -1;
    last_feed=now_ms();
    int fd=open("/dev/watchdog0"""),
         ("    return fd;\n#endif\n}", '    return fd;\n}\n#include "early_wdt.inc"'),
         ("#ifndef STATION_VM\n    int zero=0;", "    int zero=0;"),
         ("#endif\n    life->last_ping=now;", "    life->last_ping=now;"),
         ("#ifndef STATION_VM\n    /* Only a complete", "    /* Only a complete"),
         ("#endif\n    life->armed=0;", "    life->armed=0;"),
         ("    while (now_ms()<60000) usleep(20000);",
          "    if (!bootstrap_wait(60000,wire,ssh)) return 65;"),
         ("int fd=arm_watchdog(&m);", "int fd=take_watchdog(&m,&previous);"),
         ("            if (!kick(fd,pings,previous,&m)) break;",
          """            if (!kick(fd,pings,previous,&m)) break;
            life->handover=TAKEN;"""))
    edit(folder/"init.c",
         ('    if(!early_console()){', '    if(!begin_watchdog() || !early_console()){'),
         ('        child_pid=fork();', '''        queue_watchdog(ready[1]);
        child_pid=fork();'''),
         ("            if(nextbyte(ready[1],'R'))_exit(56);", """            take_socket=fcntl(ready[1],F_DUPFD_CLOEXEC,33);
            if(take_socket<0 || close(ready[1]) || nextbyte(take_socket,'R'))_exit(56);"""),
         ("            struct ram_ready ticket=", """            boot_fd=receive_watchdog(ready[0],&last_feed);
            struct ram_ready ticket="""),
         ("        usleep(50000);", """        if(!boot_tick(ready[0])) { life->stopped=1; break; }
        usleep(50000);"""),
         ('    child("/l1-filter",NULL);', '''    child("/l1-filter",NULL);
    if(!bootstrap_wait(32000,0,0))return 8;'''),
         ("""    struct timespec start={32,0};
    if(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&start,NULL) ||
       now_ms()<32000""", """    if(now_ms()<32000"""),
         ('    if(network("usb0"))return 9;', '''    progressed();
    if(network("usb0"))return 9;'''),
         ('    acm_note("usb-peer",1);', '    progressed();\n    acm_note("usb-peer",1);'),
         ('    return sk02();', '    progressed();\n    return sk02();'))


def prepare(dest, virtual=False):
    source, reference = DONORS[virtual]
    manifest = source/"build-sk02.json"
    require(sha(manifest)==reference and dest.resolve()==dest and dest.parent==OUT, "early ACM donor")
    info = read(manifest)
    require(info["vm"] is virtual and info["kernel"]==IMAGE and info["wire"]=="BV21"
            and info["credentials"]==("PUBLIC_VM" if virtual else "PROVISIONED")
            and info["duration"]==(300 if virtual else 1800)
            and info["archive"]==sha(source/"init.cpio.gz"), "wrong variant")
    dest.mkdir(mode=0o700, parents=True)
    for name, digest in info["generated"].items():
        require(Path(name).name==name and sha(source/name)==digest, "changed donor "+name)
        shutil.copyfile(source/name, dest/name)
    overlay(dest)
    if ARMED_FINISH:
        from armed_finish import render
        render(dest, edit)
    return info, sk.unpack((source/"init.cpio.gz").read_bytes())
