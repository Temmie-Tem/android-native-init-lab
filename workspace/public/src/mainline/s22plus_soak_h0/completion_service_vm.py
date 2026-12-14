"""Offline VM-only service with the short guard, kernel timestamps and mock measurements.

The ordinary session VM still controls its private read-only disk, virtual NICs,
modeled watchdog, and guest poweroff. This creates no board or live candidate.
"""
import json
import os
from pathlib import Path
import stat
import sys

if __package__:
    from . import completion as build, interleave
else:
    import completion as build
    import interleave

base = interleave.base
model = build.model

METER = """
#include <linux/module.h>
#include <linux/ktime.h>
#include <linux/atomic.h>
#include "fixture_attr.inc"

static unsigned ordinal;
static u64 previous;
static int read_fixture(char *buf, const struct kernel_param *p)
{
    u64 now = ktime_get_boottime_ns()/1000000;
    if (ordinal>=4 || now<60000 || now>750000 ||
        (ordinal && (now<previous+55000 || now>previous+65000))) return -ETIME;
    previous = now;
    atomic64_set(&completed_ms, now);
    return sysfs_emit(buf,"P1 %u %llu %llu 25762 20480 52000 128\\n",++ordinal,now,now);
}
static const struct kernel_param_ops ops={.get=read_fixture};
module_param_cb(snapshot,&ops,NULL,0400);
static int __init prepare(void)
{
    return sysfs_create_file(&THIS_MODULE->mkobj.kobj,&complete_attr.attr);
}
module_init(prepare);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("VM-only synthetic sample clock");
"""

INTERCEPT = r"""
#if !defined(BACKUP_VM) || SUSTAIN_SECONDS != 180
#error Only the short VM fixture is supported
#endif
#include <linux/reboot.h>
#include <inttypes.h>
#define now_ms uptime_ms
static int recovery_platform_ready(void) { return 1; }
static void intercepted(int nr, unsigned a, unsigned b, unsigned cmd, const char *arg)
{
    if (nr!=SYS_reboot || a!=LINUX_REBOOT_MAGIC1 || b!=LINUX_REBOOT_MAGIC2 ||
        cmd!=LINUX_REBOOT_CMD_RESTART2 || !arg || strcmp(arg,"download")) _exit(94);
    dprintf(2,"VM_GUARD intercepted ms=%" PRIu64 "\n",uptime_ms());
    fixture_shutdown(NULL,'D');
    _exit(93);
}
#define syscall intercepted
"""


def guard_service(s, source):
    if "#define BACKUP_VM" not in s:
        raise ValueError("Expected VM build")
    old = "int m4_request_end(const char *dir,char action){(void)dir;sync();return reboot(action=='N'?RB_AUTOBOOT:RB_POWER_OFF);}"
    s = build.replace(s,old,"")
    guard = source[source.index("#define RETURN_SOCKET "):source.index("static int open_bound,")]
    if guard.count("syscall(")!=1 or "syscall(SYS_reboot," not in guard:
        raise ValueError("Recheck reset interception")
    fixture = old.replace("int m4_request_end(", "static int fixture_shutdown(")
    s = build.replace(s,"int m4_start_return_owner(void){return getpid()!=1;}",
                      fixture+INTERCEPT+guard+"\n#undef syscall\n#undef now_ms\n")
    return build.replace(s,"fixture_phase=phase;return 0;",
                         'fixture_phase=phase;return return_message("/control",phase);')


def guard_meter(s):
    if "#define BACKUP_VM" not in s:
        raise ValueError("Expected VM meter")
    a = s.index("static int meter_load(void){return 0;}")
    b = s.index("#endif",a)
    return s[:a]+r'''
static int meter_load(void){return load_once("/fixture.ko");}
static int meter_line(char *buf,size_t cap)
{
    int err=parameter("/sys/module/pc_service_power/parameters/snapshot",buf,cap);
    if (!err) dprintf(2,"VM_GAUGE n=%u ms=%" PRIu64 "\n",readings+1,now_ms());
    return err;
}
'''+s[b:]


def prepare(root,out):
    if (not root.is_relative_to(model.PRIOR.resolve()) or
            not out.is_relative_to(model.PRIOR.resolve()) or out.exists()):
        raise ValueError("Use existing private objects and a new private VM directory")
    os.umask(0o077)
    guard = build.guardian_source()
    model.checked(root/"guard/init","96d4e5f54400525afe2a8a7dbadd196d241633e5ad0eb8980e6c003a06560edf")
    if guard != (root/"guard/io.c").read_text():
        raise ValueError("Different guard")
    source = model.checked(root/"meter/pc_service_power.c",
        "5360a1be9152c61818e761b6a749dd8e7087c827f15e0fb8672831e65b590cbd").decode()
    mock=out/"fixture"
    mock.mkdir(parents=True)
    a=source.index("static atomic64_t completed_ms")
    (mock/"fixture_attr.inc").write_text(source[a:source.index("\n#endif",a)]+"\n")
    (mock/"pc_service_power.c").write_text(METER)
    (mock/"Makefile").write_text("obj-m += pc_service_power.o\n")
    module = build.module(mock,root/"kernel")
    original=base.cpu_source

    def cpu_source(source,cpu,vm,owner):
        if not vm or cpu!="lan180":
            raise ValueError("VM only")
        s=original(source,cpu,vm,owner)
        return guard_meter(interleave.integrate(s,True)) if owner else guard_service(s,guard)

    dest=out/"vm"
    model.checked(base.R4/"cpio_model.py",
        "f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a")
    sys.path.insert(0,str(base.R4))
    import cpio_model as cp
    archive=cp.archive

    def vm_archive(entries):
        if ("fixture.ko" in entries or "g0q_ml030.ko" in entries or
                "disk.ko" not in entries or "station-fixture" not in entries or
                "control" not in entries or entries["control"][1]!=stat.S_IFDIR|0o700):
            raise ValueError("Unexpected VM fixture layout")
        entries["fixture.ko"]=(module.read_bytes(),stat.S_IFREG|0o400,0,0,0)
        return archive(entries)

    base.cpu_source=cpu_source
    cp.archive=vm_archive
    try:
        base.build(dest,True,idle_mode="deep",performance="current",cpu="lan180")
    finally:
        base.cpu_source=original
        cp.archive=archive
    path=dest/"build.json"
    info=json.loads(path.read_bytes())
    if not info["vm"] or info["sealed"] or info["device_actions"] or info["cpu"]!="lan180":
        raise ValueError("Unexpected output")
    image=dest/"init.cpio.gz"
    model.checked(image,info["initramfs"])
    info["components"]["fixture.ko"]=build.digest(module)
    info["mock_completion_guard"]=True
    path.write_text(json.dumps(info,indent=2)+"\n")
    print("H0 VM only",info["components"]["init"])


def check_trace(serial, normal):
    import re
    signals = ["BASE_SERVICE ", "VM_RELEASE B 0 0", "BASE_DISARMED release="+str(int(normal)),
               "BASE_SEALED disarm_received="+str(int(normal)), "VM_GUARD intercepted ms="]
    if not normal:  # An operator stop disarms before service shutdown and disk release.
        signals[1],signals[2]=signals[2],signals[1]
    positions = [serial.find(s) for s in signals]
    if (positions != sorted(positions) or any(serial.count(s)!=1 for s in signals) or
            "BASE_STOP " in serial or "METER_PARK" in serial):
        raise ValueError("Missing or unordered return evidence")
    resets = re.findall(r"VM_GUARD intercepted ms=([0-9]+)\r?\n",serial)
    if len(resets)!=1 or not 60000 <= int(resets[0]) < 820000:
        raise ValueError("Unexpected mock return")
    if normal:
        orders = re.findall(r"METER_ORDER slot=(\d+) ",serial)
        replies = re.findall(r"METER_RETURN slot=(\d+) ",serial)
        if (orders!=["1","2","3"] or replies!=orders or
                serial.count("VM_GAUGE n=1 ")!=1 or serial.count("BASE_WINDOW complete_ms=")!=1):
            raise ValueError("Missing simulated conversion or service window")
    elif "BASE_WINDOW complete_ms=" in serial:
        raise ValueError("Unexpected completion after stop")
    return int(resets[0])


def check_decisions(folder, row, serial, normal, permitted, deadline):
    """A STOP consumes its step without a new stage 12 ping."""
    import re
    from idle_report import require
    active=re.findall(r"BASE_CHECK stage=12 step=(\d+) ok=1 errno=0 ms=(\d+) value=0 (\d+) (\d+) 0\r?\n",serial)
    disabled=re.findall(r"BASE_CHECK stage=15 step=0 ok=1 errno=0 ms=(\d+) value=0 0 0 0\r?\n",serial)
    n=len(active)
    require(1<n<=154 and n==serial.count("BASE_CHECK stage=12 ")==row["active_checks"] and
            len(disabled)==serial.count("BASE_CHECK stage=15 ")==1 and row["disabled_verified"] is True,
            "missing watchdog observations")
    for i,(step,ms,flags,age) in enumerate(active):
        require(i==int(step) and int(flags) in (1,0x80000001) and int(age)<1000 and
                (not i or 4000<=int(ms)-int(active[i-1][1])<15000),"bad watchdog state")
    require(int(disabled[0])>=int(active[-1][1]) and
            serial.rindex("BASE_CHECK stage=12 ") < serial.index("BASE_CHECK stage=15 ") <
            serial.index("BASE_DISARMED release="),"bad disarm order")
    count=n if normal else n+1
    files=sorted(folder.glob("step-*.json"))
    require(count==row["steps"] and files==[folder/f"step-{i:02x}.json" for i in range(count)],
            "incomplete progress records")
    require(not (folder/"session-lost.json").exists() and
            (folder/"done.json").exists()==normal and (folder/"stop.json").exists()!=normal,
            "conflicting session outcome")
    stop=deadline
    if not normal:
        event=json.loads((folder/"stop.json").read_bytes())
        stop=event["at"]
        require(event["reason"]=="VM stop" and type(stop) is int and permitted<=stop<deadline,
                "missing stop request")
    last=permitted
    for i,path in enumerate(files):
        step=json.loads(path.read_bytes())
        at=step["at"]
        require(type(at) is int and last<=at<deadline and type(step["step"]) is int and
                step["step"]==i and (at<stop)==(i<n) and
                step["decision"]==("CONT" if i<n else "STOP"),"wrong decision or time")
        last=at
    return n


def verify(out):
    """Recompute VM-only evidence. No real board binding or acceptance."""
    from mainline.s22plus_wdt_h0 import watchdog_owner
    from mainline.s22plus_wdt_h0.session import sustain
    from idle_report import require
    import s22plus_autonomous_inspect_v1 as inspect
    if not out.is_relative_to(model.PRIOR.resolve()) or not __debug__:
        raise ValueError("Expected an offline build and enabled checks")
    dest=out/"vm"
    info=json.loads((dest/"build.json").read_bytes())
    require(info["mock_completion_guard"] and info["vm"] and not info["sealed"] and
            not info["device_actions"] and info["cpu"]=="lan180","not a VM-only fixture")
    model.checked(model.KERNEL,info["kernel"])
    entries,_=inspect.initramfs_entries(model.checked(dest/"init.cpio.gz",info["initramfs"]))
    members={e["name"]:e["data"] for e in entries}
    require(len(entries)==len(members) and "g0q_ml030.ko" not in members,"unexpected RAM image")
    for name,digest in info["components"].items():
        require(base.sha(members[name])==digest,"component digest")
    require(members["fixture.ko"]==(out/"fixture/pc_service_power.ko").read_bytes() and
            members["init"]==(dest/"init").read_bytes(),"wrong fixture")
    require(build.guardian_source().split("#define RETURN_SOCKET ",1)[1].split("static int open_bound,",1)[0]
            in (dest/"debian/service.c").read_text(),"changed return loop")
    summary=dict(physical=False,device_actions=0,authority=False,watchdog="modeled",
                 guard="intercepted",init=info["components"]["init"],image=info["initramfs"])
    for case in ("service-stop","normal"):
        folder=out/case
        normal=case=="normal"
        def read(name):
            return json.loads((folder/name).read_bytes())
        row=read("result.json")
        permit=read("consumed.json")
        grant=read("switch-consumed.json")
        require(row["case"]==case and row["vm"] and not row["physical"] and
                row["watchdog"]=="modeled" and row["kernel"]==info["kernel"] and
                row["initramfs"]==grant["image"]==permit["image"]==info["initramfs"] and
                grant["boot"]==permit["boot"] and grant["task"]==permit["task"],"run binding")
        serial=model.checked(folder/"serial.log",row["serial_sha256"]).decode(errors="replace")
        stamp=check_trace(serial,normal)
        require(row["done"]==normal==(folder/"done.json").exists() and
                row["read_only_seal"] and row["ssh_http_verified"] and
                row["tls"]==("completed" if normal else "stopped"),"wrong VM result")
        active=check_decisions(folder,row,serial,normal,permit["at"],grant["at"]+780*10**9)
        summary[case]=dict(guard_ms=stamp,serial=row["serial_sha256"],done=normal,
                           continued=active,stopped=int(not normal))
        if not normal:
            continue
        policy=dict(end_ns=grant["at"]+780*10**9,panel_r4=True,idle_mode="deep")
        facts=watchdog_owner._session_proof(folder,policy,permit,grant,[],permit["route"])
        steps=len(facts["progress_acknowledgements"])
        require(facts["session_end"]=="DISARMED" and steps==row["steps"]==active
                and row["disabled_verified"] and row["service_window_ms"]>=212000 and
                facts["idle_report"]["sha256"]==build.digest(folder/"idle.json"),"step proof")
        measured=sustain.measurement(bytes.fromhex(read("idle.json")["raw"]),"lan180",steps)
        require(measured["status"]=="MEASURED","incomplete load")
        lan=sustain.lan(folder,measured)
        ssh=list(folder.glob("perf-ssh-*/result.json"))
        require(len(ssh)==5 and all(json.loads(p.read_bytes())["status"]=="VERIFIED" for p in ssh),
                "incomplete service checks")
        stamps=[b["end_ms"] for b in measured["battery"]]
        require(stamps[-1]<=stamp<stamps[-1]+90000,"return age")
        summary[case].update(steps=steps,cpu_s=measured["elapsed_s"],gauge_ms=stamps,
                             http=lan["requests"],lan_s=lan["seconds"])
    return summary


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="verify":
        print(json.dumps(verify(Path(sys.argv[2]).resolve()),indent=2))
        raise SystemExit
    if len(sys.argv)!=3:
        raise SystemExit("Expected short objects and a new private directory")
    prepare(*(Path(arg).resolve() for arg in sys.argv[1:]))
