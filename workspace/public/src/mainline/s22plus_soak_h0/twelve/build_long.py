"""Generate separate long-service objects and a runnable QEMU-only bundle.

No enrollment, live host owner, approval, physical launcher or Odin transport.
The 180 s pilot and all source donors are immutable. Use a new private path.
"""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import completion as old
import completion_service_vm as joint
if __package__:
    from . import plan
else:
    import plan

model=old.model
base=joint.base
change=old.replace
checked=model.checked
ROOT=model.PRIOR/"s22plus-soak-12h-h0-20261214"
PILOT=ROOT/"pilot/build"
REFERENCE=model.PRIOR/"s22plus-nine-hour-soak-h0-20261214/meter-interleave/recheck-1624/bounded"
KERNEL_SHA="3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c"
TRANSPORT_SHA="15bee014dbc4667fa6e1839213212a5d3cfe36cc1644d246ce2c51cb907d2127"


def insert(s,a,b,body):
    start=s.index(a)
    end=s.index(b,start)
    return change(s,s[start:end],body+"\n")


def guardian(p):
    limits=p.limits()
    # The short VM check crosses its intentionally compressed 150 s alarm.
    early=150 if p.name=="check" else 820
    s=old.guardian_source()
    if s!=(REFERENCE/"guard/io.c").read_text():
        raise ValueError("Pilot guardian changed")
    s=change(s,"#define M4_FALLBACK_MS 820000ULL",
             f'#define SOAK_EARLY_MS {early}000ULL\n#define M4_FALLBACK_MS {limits["fallback"]}000ULL')
    s=change(s,"#define M4_LAST_RESET_MS 825000ULL", f'#define M4_LAST_RESET_MS {limits["reset"]}000ULL')
    s=change(s,"    if (before < 165000) return 1;", "    if (before < 60000) return 0;")
    s=insert(s,"static void return_owner(int ready_fd)", "static int return_armed;",
             (HERE/"handoff.inc").read_text())
    s=change(s,"    int ready[2];if (pipe2(ready,O_CLOEXEC)) return errno;",
        """    int link[2];
    if (socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,link)) return errno;
    soak_channel=link[0];guard_channel=link[1];
    int ready[2];if (pipe2(ready,O_CLOEXEC)) return errno;""")
    s=change(s,"if (!child) { close(ready[0]);return_owner(ready[1]);_exit(75); }",
             """if (!child) { close(soak_channel);close(ready[0]);return_owner(ready[1]);_exit(75); }
    close(guard_channel);guard_channel=-1;""")
    return change(s,"phase=='B'?804999:554999",f"phase=='B'?{limits['seal']*1000-1}:554999")


def code(p,vm,guard):
    kind="vm" if vm else "board"
    service=checked(PILOT/kind/"debian/service.c",(
        "b29a78b0eae340fc887a8940c5a0f5844885075a225f730472df8b11c9566ea7" if vm else
        "2899c1007b6e14afaee4f7c2a11a334fed852c6538aec5d243b7aeb5e04f9928")).decode()
    owner=checked(PILOT/kind/"owner.c",(
        "d441639924ca1a1dbc029835f130cac1709457a1ace0d19f811c702d5999b6dd" if vm else
        "4f77d61f98d685d536ae8f9f0bd01be1108f2a2c1ffa9e4276a11c88b653ff54")).decode()
    if vm:
        guard=guard[guard.index("#define RETURN_SOCKET"):guard.index("static int open_bound,")]
        service=insert(service,"#define RETURN_SOCKET ","#undef syscall",guard)
        service=change(service,"SUSTAIN_SECONDS != 180",f"SUSTAIN_SECONDS != {p.seconds}")
    def common(s):
        s=change(s,"#define SUSTAIN_SECONDS 180U",f"#define SUSTAIN_SECONDS {p.seconds}U")
        return insert(s,"struct long_sample {","static const unsigned domains",(HERE/"packet.inc").read_text())
    service=common(service)
    owner=common(owner)
    service=change(service,"extern int session_watchdog(int ready);",
                   "extern int soak_channel;\nextern int session_watchdog(int ready);")
    service=change(service,"    close(pair[1]);\n    struct pollfd p={pair[0],POLLIN,0};",
        """    close(pair[1]);
    if(send(soak_channel,&child,sizeof child,MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof child)
        fail("guard coordinator identity");
    close(soak_channel);soak_channel=-1;
    struct pollfd p={pair[0],POLLIN,0};""")
    service=change(service,"TRACE.count>=62","TRACE.count>=4322")
    service=change(service,"static _Atomic unsigned halted,work[8];",
                   "static _Atomic unsigned halted;\nstatic _Atomic uint64_t work[8];")
    if service.count("749000")!=2:
        raise ValueError("Recheck service ceiling")
    service=service.replace("749000",str(1000*p.limits()["service"]))
    owner=change(owner,"#define SERVICE_END 780000U",f'#define SERVICE_END {p.limits()["host"]}000U')
    owner=change(owner,"#define RUN_LIMIT 760000U",f'#define RUN_LIMIT {p.limits()["owner"]}000U')
    owner=change(owner,"#define MAX_STEPS 154",f"#define MAX_STEPS {plan.MAX_STEPS}")
    owner=insert(owner,"static int continued(int fd,", "/* SESSION only,", (HERE/"owner.inc").read_text())
    owner=insert(owner,"static int idle_publish(int ctl)", "static int exercise(int ctl)", (HERE/"publish.inc").read_text())
    owner=change(owner,'_Static_assert(SUSTAIN_SECONDS == 180, "short rehearsal only");',
                 '_Static_assert(SUSTAIN_SECONDS <= 43210, "excess duration");')
    owner=change(owner,"static struct long_meter history[11];","static struct long_meter history[METER_SLOTS];")
    owner=change(owner,"        history[readings++]=(struct long_meter){s->begin,s->end,s->processed,s->deci};",
                 """        if(!select_long_timer())return meter_fail(9);
        history[readings++]=(struct long_meter){s->begin,s->end,s->processed,s->deci};""")
    owner=change(owner,"if(tag!='H' || !readings", "if(tag!='H' || !long_ready || !readings")
    return service,owner


def relay():
    s=checked(PILOT/"vm/transport.go",TRANSPORT_SHA).decode()
    s=change(s,'"encoding/pem"','"encoding/pem"\n    "encoding/binary"')
    return insert(s,"for step := byte(0); step < 154;", "// Receive exactly one bounded report",
                  (HERE/"relay.inc").read_text())


def compile_init(dest, p, vm):
    guard=guardian(p)
    service,owner=code(p,vm,guard)
    (dest/"debian").mkdir()
    (dest/"debian/service.c").write_text(service)
    for name in ("phase_peer.h","peer_constants.h"):
        shutil.copyfile(PILOT/("vm" if vm else "board")/"debian"/name,dest/"debian"/name)
    shutil.copyfile(HERE.parent/"guard.h",dest/"debian/guard.h")
    (dest/"owner.c").write_text(owner)
    for f in ("board.inc","phase_peer.h","pc_power_calibration.h","peer_constants.h"):
        shutil.copyfile(PILOT/("vm" if vm else "board")/f,dest/f)
    shutil.copyfile(HERE.parent/"guard.h",dest/"guard.h")
    args=["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
          "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
          "-Wno-misleading-indentation",*[k for x in old.INCLUDES for k in ("-I",x)]]
    extra=[]
    if not vm:
        (dest/"io.c").write_text(guard)
        for f in ("m4_donor_peer.inc","m4_partition.inc"):
            shutil.copyfile(REFERENCE/"guard"/f,dest/f)
        extra=[dest/"io.c"]
    old.run([*args,dest/"debian/service.c",dest/"owner.c",*extra,"-o",dest/"init"])
    (dest/"transport.go").write_text(relay())
    old.run(["gofmt","-w",dest/"transport.go"])
    subprocess.run(["go","build","-buildvcs=false","-trimpath","-ldflags=-s -w -buildid=",
                    "-o",dest/"transport",dest/"transport.go"],check=True,timeout=120,
                   env=dict(os.environ,GOOS="linux",GOARCH="arm64",CGO_ENABLED="0",GOPROXY="off"))
    for name in ("init","transport"):
        if "ARM aarch64" not in subprocess.check_output(["file",dest/name],text=True):
            raise ValueError("Unexpected executable")


def mock_meter(dest,p):
    dest.mkdir()
    src=checked(PILOT/"fixture/pc_service_power.c",
        "8eb36306e9257db0cf9d8a268e5e1fc546e232acd5f84b8105f90e3731bf9d77").decode()
    src=change(src,"ordinal>=4",f'ordinal>={p.counts()["battery"]}')
    src=change(src,"now>750000",f'now>{p.limits()["meter"]*1000}')
    (dest/"pc_service_power.c").write_text(src)
    (dest/"Makefile").write_text("obj-m += pc_service_power.o\n")
    original=checked(REFERENCE/"meter/pc_service_power.c",
        "5360a1be9152c61818e761b6a749dd8e7087c827f15e0fb8672831e65b590cbd").decode()
    i=original.index("static atomic64_t completed_ms")
    (dest/"fixture_attr.inc").write_text(original[i:original.index("\n#endif",i)]+"\n")
    return old.module(dest,REFERENCE/"kernel")


def build_vm(out,p):
    module=mock_meter(out/"fixture",p)
    checked(base.R4/"cpio_model.py","f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a")
    sys.path.insert(0,str(base.R4))
    import cpio_model as cp
    captured=[]
    archive=cp.archive

    def save(rows):
        captured.append(dict(rows))
        return archive(rows)

    ref=out/"reference"
    cp.archive=save
    try:
        base.build(ref,True,idle_mode="deep",performance="current",cpu="lan180")
    finally:
        cp.archive=archive
    entries,=captured
    info=json.loads((ref/"build.json").read_bytes())
    if (info["sealed"] or not info["vm"] or info["device_actions"] or
            info["kernel"]!=KERNEL_SHA or "disk.ko" not in entries or "g0q_ml030.ko" in entries or
            "station-fixture" not in entries or "fixture.ko" in entries or
            base.sha(archive(entries))!=info["initramfs"]):
        raise ValueError("Not the unmodified reference virtual guest")
    dest=out/"vm"
    dest.mkdir()
    compile_init(dest,p,True)
    shutil.copytree(ref/"keys",dest/"keys")
    entries["fixture.ko"]=(module.read_bytes(),stat.S_IFREG|0o400,0,0,0)
    for name in ("init","transport"):
        entries[name]=((dest/name).read_bytes(),*entries[name][1:])
    for name in ("fixture.ko","init","transport"):
        info["components"][name]=base.sha(entries[name][0])
    ram=archive(entries)
    (dest/"init.cpio.gz").write_bytes(ram)
    info.update(initramfs=base.sha(ram),profile=p.name,wire="S12-v2",cpu="soak12-"+p.name,
                panel_window=p.seconds+32,seconds=p.seconds,physical=False,authority=False)
    (dest/"build.json").write_text(json.dumps(info,indent=2)+"\n")
    return info


def prepare(out,name):
    out=out.resolve()
    p=plan.Plan(name)
    if not __debug__ or not out.is_relative_to(ROOT.resolve()) or out.exists():
        raise ValueError("Require new private H0 output")
    os.umask(0o077)
    out.mkdir(mode=0o700,parents=True)
    info=build_vm(out,p)
    print(name,info["components"]["init"],info["initramfs"])


if __name__=="__main__":
    if len(sys.argv)!=3:
        raise SystemExit("Expected fresh private output and profile")
    prepare(Path(sys.argv[1]),sys.argv[2])
