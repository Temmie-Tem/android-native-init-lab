"""Clock-only VM specialization. Never selected by the board packager."""
from pathlib import Path
import os
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_board import HOME, HERE, SRC, build, assemble, archive, pin, publish, render, require, only
import station_soak_vm as lab

# In virtual time, the alarm handoff and first thermal check run at the
# ordinary 60 s bound. Thereafter model a 200 ms supervisor tick. Actual
# kernel uptime remains untouched in SK02 rows.
TIME = r"""
#ifndef STATION_VM
#error clock fixture is not a board input
#endif
static pid_t model_owner;
static uint64_t modeled_now(void) {
    uint64_t t=now_ms(), base=life->epoch;
    if (!base || t<base) return t;
    /* Wire, gauge and coordinator observe one simulated tick. The
     * independent guardian retains its own running wall clock. */
    return model_owner ? base+life->elapsed : base+(t-base)*60;
}
static int modeled_sleep(clockid_t id,int flags,const struct timespec *ts,struct timespec *rem) {
    uint64_t t=ts->tv_sec*1000+ts->tv_nsec/1000000;
    while (!life->epoch && t>now_ms()+1000) usleep(10000);
    uint64_t base=life->epoch;
    if (!base || t<base) return clock_nanosleep(id,flags,ts,rem);
    uint64_t at=base*1000000+(t-base)*1000000/60;
    struct timespec target={at/1000000000,at%1000000000};
    int rc=clock_nanosleep(id,flags,&target,rem);
    if (model_owner==getpid()) life->elapsed=t-base;
    return rc;
}
#define now_ms modeled_now
#define clock_nanosleep modeled_sleep
"""


def model(folder):
    require(folder.parent==HOME and folder.resolve()==folder,"private VM destination")
    folder.mkdir(mode=0o700)
    render(folder,True)
    guard=(HERE/"board_guard.inc").read_text()
    guard=only(guard,"struct life {","struct life {\n    _Atomic uint64_t elapsed;")
    (folder/"board_guard.inc").write_text(only(guard,"static struct life *life;",
                                                "static struct life *life;\n"+TIME))
    live=(HERE/"board_live.inc").read_text()
    live=only(live,"helper(parent); radio_wire(addr);","helper(parent); model_owner=-1; radio_wire(addr);")
    live=only(live,"helper(parent); gauge();","helper(parent); model_owner=-1; gauge();")
    (folder/"board_live.inc").write_text(only(live,"life->epoch=start;",
                                              "model_owner=getpid();life->epoch=start;"))
    build.credentials(folder/"keys")
    subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",folder/"keys/host"],check=True)
    subprocess.run(["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
                    "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
                    "-Wno-misleading-indentation","-I",SRC/"native-init","-I",folder,"-I",HERE,
                    "-I",SRC/"mainline/s22plus_soak_h0","-DSOAK_DURATION=43200","-DSTATION_VM",
                    "-DBACKUP_VM","-DCANARY_H0_VM",folder/"init.c",HERE/"meter.c","-o",folder/"init"],
                    env=dict(PATH="/usr/bin:/bin",TMPDIR=str(folder)),check=True,timeout=45)
    require(b"ARM aarch64" in subprocess.check_output(["file",folder/"init"]),"ABI")
    ram=archive(assemble(folder,True))
    (folder/"init.cpio.gz").write_bytes(ram)
    publish(folder/"build-sk02.json",dict(vm=True,authority=False,device_actions=0,scale=60,
            duration=43200,archive=build.sha(ram),kernel=build.PERF_SHA,init=pin(folder/"init"),
            sources=[pin(p) for p in (HERE/"build_board.py",HERE/"station_model.py",
            HERE/"board_guard.inc",HERE/"board_live.inc",HERE/"radio_wire.inc",HERE/"meter.c",
            HERE/"meter.h",HERE/"guest.c",HERE/"ram_guard.h",HERE/"soak_lease.sh",
            folder/"board_guard.inc",folder/"board_live.inc")]))
    # The existing live observer defaults to unscaled wall time. Only its
    # two clock parameters change in this test harness.
    program=Path(lab.__file__).read_text()
    program=only(program,'watch,info["duration"],1).observe()', 'watch,info["duration"],60).observe()')
    program=only(program,'trace.read_bytes().splitlines()],1,', 'trace.read_bytes().splitlines()],60,')
    program=only(program,'(info["duration"]+170)*SECOND','(info["duration"]//60+170)*SECOND')
    (folder/"clock_lab.py").write_text(program)
    scope=dict(vars(lab),__file__=str(folder/"clock_lab.py"))
    exec(compile(program,"clock_lab.py","exec"),scope)
    scope["run"](folder)


if __name__=="__main__":
    os.umask(0o077)
    model(HOME/sys.argv[1])
