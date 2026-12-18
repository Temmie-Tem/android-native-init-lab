"""Offline board02 overlay. No key generation or device entry point."""
import os
import shutil
import sys

import bv2_12h as duration
from bv2_12h import HOME, HERE, SRC, SK, base, build, l1, only, sk, pin, publish, read, require, sha, verify

DEST = base.OUT/"s22plus-bv2-12h-board-1"
LAB = HOME/"qualification"
DONORS = {"board":"776ed5db888e7634acfd534cbe5834cd231721f93484c8f4b3442443fcc4b304",
          "vm":"368c4aed407223b039fa17eecb51dbc25b7390ae5ba1e0cd2a5cafd4e3309085"}
OVERLAY = ("route.inc","policies.inc")


def edit(folder, file, *edits):
    path = folder/file
    text = path.read_text()
    for a,b in edits:
        text = only(text,a,b)
    path.write_text(text)


def render(folder, virtual, scale):
    for key in OVERLAY:
        shutil.copyfile(HERE/key,folder/key)
    edit(folder,"init.c",
         ('#include "board_guard.inc"', '#include "route.inc"\n#include "board_guard.inc"'),
         ('if(system_vm_usb())return 8;', 'if(system_vm_usb() || !pre_route())return 8;'),
         ('    mx_begin();','    if(!pre_route() || !recovery_platform_ready())return 8;\n    mx_begin();'),
         ("        station();", "        for(const char *p=completed; *p; ++p)mark(*p);"))
    edit(folder,"board_guard.inc",("struct life {","""struct life {
    char policies[3][32];
    unsigned char panel[1536];
    unsigned panel_bytes;"""))
    edit(folder,"panel_gate.inc",("    if (!panel_done(frame,n)) return 0;", """    if (!panel_done(frame,n)) return 0;
    life->panel_bytes=n-2;
    memcpy(life->panel,frame+2,n-2);"""))
    edit(folder,"endpoint.inc",("        if (!life->epoch) return 0;", """        if (!life->epoch || !life->panel_bytes || life->panel_bytes>sizeof life->panel) return 0;
        memcpy(buf+n,life->policies,sizeof life->policies);
        n+=sizeof life->policies;
        memcpy(buf+n,life->panel,life->panel_bytes);
        n+=life->panel_bytes;"""))
    edit(folder,"board_live.inc",
         ('#include "panel_gate.inc"', '#include "panel_gate.inc"\n#include "policies.inc"'),
         ('if (!guardian_alive() || !within_limits(&m,&previous))',
          'if (!policies() || !guardian_alive() || !within_limits(&m,&previous))'),
         ('    return rc?rc:result;', '    if(!rc && !result)shutdown_note(pings);\n    return rc?rc:result;'))
    if virtual:
        edit(folder,"battery.inc",("50000+16*k","50000+16*(k%11)"))
    if scale==40:
        # The synthetic gauge runs on the model clock. Export its actual
        # kernel timestamp, as for the other BOOTTIME fields in the VM.
        import station_model
        clock = only(only(station_model.TIME, "(t-base)*60", "(t-base)*40"),
                     "(t-base)*1000000/60","(t-base)*1000000/40")
        # Gauge and supervisor are different processes. Don't let the
        # fixture publish an acquisition before its simulated alarm.
        clock=only(clock,"    return rc;", """    if(model_owner==-2)
        while (modeled_now()<t && !life->returning) usleep(100);
    return rc;""")
        edit(folder,"board_guard.inc",
             ("struct life {","struct life {\n    _Atomic uint64_t elapsed;"),
             ("static struct life *life;", "static struct life *life;\n"+clock))
        edit(folder,"board_guard.inc",("t>=w.battery_ms+35000) break;", """t>=w.battery_ms+35000) {
                dprintf(2,"VM_STALE cpu=%lu ping=%lu gauge=%lu\\n", t-w.cpu_ms,t-w.ping_ms,t-w.battery_ms);
                break;
            }"""))
        edit(folder,"battery.inc",("struct battery_reading {","struct battery_reading {\n    unsigned actual;"))
        edit(folder,"board_live.inc",
             ("helper(parent); radio_wire(addr);","helper(parent); model_owner=-1; radio_wire(addr);"),
             ("helper(parent); gauge();","helper(parent); model_owner=-2; gauge();"),
             ("life->epoch=start;","model_owner=getpid();life->epoch=start;"),
             ("        life->battery=r->battery_mc;", "        r->actual=clock_ms();\n        life->battery=r->battery_mc;"),
             ("fresh(r->end_ms,row.boot_ms,5000)","fresh(r->end_ms,now,5000) || !fresh(r->actual,row.boot_ms,5000/40)"),
             ("row.gauge_ms=r->end_ms;","row.gauge_ms=r->actual;"))
        path=folder/"board_live.inc"
        before,loop=path.read_text().split("    int result=70;")
        loop=loop.replace(") break;", """) {
            dprintf(2,"VM_STOP line=%d t=%lu cpu=%lu gauge=%lu lan=%lu usb=%lu link=%lu reason=%d failed=%d returning=%d stopped=%d acquired=%u rows=%u\\n",
                __LINE__, now_ms(),life->last_cpu,life->gauge_end,life->lan,life->usb,radio_until,
                m.current.reason,life->failed,life->returning,life->stopped,life->acquired,life->head);
            break;
        }""")
        path.write_text(before+"    int result=70;"+loop)
        edit(folder,"board_live.inc",("static void gauge(void)", """#define fail_helper() do { dprintf(2,"VM_GAUGE failure=%d\\n",__LINE__); fail_helper(); } while(0)
static void gauge(void)"""))


def construct(folder, mode):
    virtual = mode!="board"
    name = "vm" if virtual else "board"
    scale = 40 if mode=="model" else 1
    seconds = {"model":43200,"board":43200,"realtime":1800,"short":300}[mode]
    src = HOME/(name+"02")/name
    receipt = pin(src/"build-sk02.json")
    require(receipt["sha256"]==DONORS[name],"wrong duration donor")
    old = read(verify(receipt))
    require(old["vm"] is virtual and old["kernel"]==sha(l1.IMAGE) and old["dtb"]==sha(base.DTB)
            and old["archive"]==sha(src/"init.cpio.gz") and old["transport"]==sha(src/"transport"),"duration files")
    folder.mkdir(mode=0o700)
    for k,v in old["generated"].items():
        require(sha(src/k)==v,"duration input")
        shutil.copyfile(src/k,folder/k)
    shutil.copyfile(src/"transport",folder/"transport")
    render(folder,virtual,scale)
    flags = ["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"] if virtual else []
    cmd = l1.compile_arm(folder,"init",["-static","-ffunction-sections","-fdata-sections",
        "-Wl,--gc-sections","-Wno-unused-function","-Wno-misleading-indentation",
        "-I",SRC/"native-init","-I",SK,"-I",SRC/"mainline/s22plus_soak_h0",
        f"-DSOAK_DURATION={seconds}",*flags,folder/"init.c",folder/"meter.c"])
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    if virtual:
        shutil.copytree(src/"keys",folder/"keys")
        require(all(ram[k][0]==(folder/"keys"/v).read_bytes() for k,v in sk.MEMBERS.items()), "VM identity drift")
    else:
        from external import provision
        provision(ram,folder)
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
    blob = sk.archive(ram)
    require(sk.unpack(blob)==ram,"archive mismatch")
    (folder/"init.cpio.gz").write_bytes(blob)
    sources = [HERE/k for k in (*OVERLAY,"provision.py")]
    if scale==40:
        sources.append(SK/"station_model.py")
    if not virtual:
        sources.append(HERE/"external.py")
    info=dict(old,donor=receipt,duration=seconds,scale=scale,command=cmd,archive=build.sha(blob),
        init=sha(folder/"init"),credentials="PUBLIC_VM" if virtual else "PROVISIONED",
        files={k:build.sha(v[0]) for k,v in ram.items()},
        generated={k:sha(folder/k) for k in (*old["generated"],*OVERLAY)},sources=[pin(p) for p in sources])
    return publish(folder/"build-sk02.json",info)


if __name__=="__main__":
    os.umask(0o077)
    base.configure()
    l1.bind()
    mode, label = sys.argv[1:]
    root = DEST if mode=="board" else LAB
    root.mkdir(mode=0o700,exist_ok=True)
    path = root/label
    require(path.parent==root and path.resolve()==path,"indirect destination")
    print(construct(path,mode)["sha256"])
