"""Offline board02 overlay. No key generation or device entry point."""
import os
import shutil
import sys

import bv2_12h as duration
from bv2_12h import HOME, HERE, SRC, SK, base, build, l1, only, sk, pin, publish, read, require, sha, verify
import s22plus_bv2_layout_v1 as layout_check

ACM = os.environ.get("BV2_ACM") == "1"
DEST = sk.OUT/"s22plus-bv2-acm-12h-board" if ACM else base.OUT/"s22plus-bv2-12h-board-2"
EARLY = os.environ.get("BV2_EARLY") == "1"
if EARLY:
    require(ACM, "early bind requires the ACM kernel")
    DEST = sk.OUT/"s22plus-bv2-early-fsa-board"
BOARD_SECONDS = 1800 if EARLY else 43200
LAB = DEST/"qualification"
INPUTS = l1.RETAINED/"activation"
DONORS = {"board":"776ed5db888e7634acfd534cbe5834cd231721f93484c8f4b3442443fcc4b304",
          "vm":"368c4aed407223b039fa17eecb51dbc25b7390ae5ba1e0cd2a5cafd4e3309085"}
OVERLAY = ("route.inc","policies.inc")


def configure():
    require((ACM or base.ROOT == base.PRIVATE.parents[1]) and DEST.resolve() == DEST and
            INPUTS.resolve() == INPUTS, "use main with retained base-v2 inputs")
    DEST.mkdir(mode=0o700, exist_ok=True)
    base.check_inputs(DEST)
    l1.bind()


def donor(name):
    src = INPUTS/(name+"02")/name
    receipt = pin(src/"build-sk02.json")
    require(receipt["sha256"]==DONORS[name],"wrong duration donor")
    old = read(verify(receipt))
    require(old["vm"] is (name=="vm") and old["kernel"]==l1.L1_IMAGE_SHA and old["dtb"]==sha(base.DTB)
            and old["archive"]==sha(src/"init.cpio.gz") and old["transport"]==sha(src/"transport"),"duration files")
    return src,receipt,old


def board_layout():
    src,_,old = donor("board")
    require(old["credentials"]=="INERT_BOARD","private VM donor")
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    l1.root_interpreter(ram)
    return ram


# Only these payloads can differ in QEMU. The original ARM ELFs for iw,
# wpa_cli and the supplicant remain in place, as do all modules and links.
VM_SLOTS = layout_check.VM_SLOTS


def same_layout(board, vm):
    require(list(board)==list(vm), "VM member order or set differs")
    for name,(data,*meta) in board.items():
        other,*attrs = vm[name]
        require(meta==attrs and (data==other or name in VM_SLOTS and meta[0]>>12==8),
                "VM layout differs at "+name)


def simulate(folder, ram, fixture, panel_error=None):
    # Carry only the public VM hardware scripts in the simulated PID1.
    # Materialize them in guest RAM *after* the original filter exec.
    helpers = {"setup":"setup", "tool":"tool", "diag":"diag", "model-panel-result":"model-panel-result",
               "vm-iw":"network/iw", "vm-wpa_cli":"network/wpa_cli"}
    body = ['static int vm_fixtures(void){']
    for dest,name in helpers.items():
        payload,mode,*_ = fixture[name]
        if EARLY and dest=="setup":
            # Rename only. The guest configures the virtual peer after BV2ALLOW.
            payload=payload[:payload.index(b'"$b" ifconfig usb0')]
        if panel_error is not None and name=="model-panel-result":
            payload=panel_error
        require(0<len(payload)<=4096 and mode in (0o100555,0o100400),"VM fixture type")
        body.append('    { static const unsigned char b[]={' + ','.join(map(str,payload)) + '};')
        body.append(f'      int fd=open("/{dest}",O_WRONLY|O_CLOEXEC|O_CREAT|O_EXCL,0{mode&511:o});'
                    ' if(fd<0 || write(fd,b,sizeof b)!=sizeof b || close(fd))return 1; }')
    body.append('    return 0;\n}')
    # PID1 can query the hang fixture before the observer first runs.
    # Read that same public selector from memory until the scripts exist.
    require(fixture["diag"][0]==b"diag=ok\n","wrong VM selector")
    edit(folder,"init.c",('FILE *f=fopen("/diag","r");',
         'char selector[]="diag=ok\\n"; FILE *f=fmemopen(selector,sizeof selector-1,"r");'),
         ('static int system_vm_usb(void){child("/setup",NULL);return 0;}',
         '\n'.join(body)+'\nstatic int system_vm_usb(void){if(vm_fixtures())return 1;child("/setup",NULL);return 0;}'))
    for name in VM_SLOTS - {"init","network/station.conf"}:
        payload=fixture[name][0]
        if name=="network/station":
            for prog in ("iw","wpa_cli"):
                payload=only(payload.decode(),"/run/net/"+prog,"/vm-"+prog).encode()
        ram[name]=(payload,*ram[name][1:])
    # The inert station.conf is never opened by virtual hardware.
    require(ram["network/station.conf"][0]==base.h0_identity.SENTINEL,"unexpected station secret")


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


def construct(folder, mode, *, panel_error=None):
    virtual = mode!="board"
    name = "vm" if virtual else "board"
    scale = 40 if mode=="model" else 1
    seconds = {"model":43200,"board":BOARD_SECONDS,"realtime":1800,"short":300}[mode]
    src,receipt,old = donor(name)
    ram = board_layout()
    layout = ram.copy()
    folder.mkdir(mode=0o700)
    for k,v in old["generated"].items():
        require(sha(src/k)==v,"duration input")
        shutil.copyfile(src/k,folder/k)
    shutil.copyfile(src/"transport",folder/"transport")
    render(folder,virtual,scale)
    extra = ()
    if ACM:
        from acm import board
        board.kernel()
        shutil.copyfile(board.HERE/"boot.inc", folder/"boot.inc")
        extra = ("boot.inc",)
        for name, overlay in (("board.inc", board.gadget), ("init.c", board.messages)):
            path = folder/name
            path.write_text(overlay(path.read_text()))
    if EARLY:
        from acm_early import build_early
        build_early.render(folder, virtual, scale)
        extra += ("early.inc",)
    if virtual:
        require(old["credentials"]=="PUBLIC_VM","private VM fixture")
        simulate(folder,ram,sk.unpack((src/"init.cpio.gz").read_bytes()),panel_error)
    flags = ["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"] if virtual else []
    if EARLY and virtual:
        # MX_FAKE assertions embed __FILE__. Use the original trial source
        # name for every repeat, without changing or stripping assertions.
        canonical = LAB/{"realtime":"rt01", "model":"model01", "short":"short01"}[mode]
        flags.append(f"-fmacro-prefix-map={folder}={canonical}")
    cmd = l1.compile_arm(folder,"init",["-static","-ffunction-sections","-fdata-sections",
        "-Wl,--gc-sections","-Wno-unused-function","-Wno-misleading-indentation",
        "-I",SRC/"native-init","-I",SK,"-I",SRC/"mainline/s22plus_soak_h0",
        f"-DSOAK_DURATION={seconds}",*flags,folder/"init.c",folder/"meter.c"])
    if virtual:
        shutil.copytree(src/"keys",folder/"keys")
        require(all(ram[k][0]==(folder/"keys"/v).read_bytes() for k,v in sk.MEMBERS.items()), "VM identity drift")
    else:
        from external import provision
        provision(ram,folder)
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
    same_layout(layout,ram)
    blob = sk.archive(ram)
    require(sk.unpack(blob)==ram,"archive mismatch")
    (folder/"init.cpio.gz").write_bytes(blob)
    sources = [HERE/k for k in (*OVERLAY,"provision.py","build_l1.py","build_l0.py")]
    sources.append(base.ROOT/"workspace/public/src/scripts/revalidation/s22plus_bv2_layout_v1.py")
    if ACM:
        sources.extend(board.HERE/name for name in ("board.py","boot.inc","build.sh","console.config"))
        sources.append(board.OUT/"kernel.sha256")
    if EARLY:
        sources.extend(build_early.HERE/k for k in ("build_early.py","early.inc","diagnostic.inc","fixture.inc"))
    if scale==40:
        sources.append(SK/"station_model.py")
    if not virtual:
        sources.append(HERE/"external.py")
    info=dict(old,kernel=sha(l1.IMAGE),config=sha(l1.KERNEL/".config"),donor=receipt,layout_donor=pin(INPUTS/"board02/board/build-sk02.json"),
        duration=seconds,scale=scale,command=cmd,archive=build.sha(blob),
        init=sha(folder/"init"),credentials="PUBLIC_VM" if virtual else "PROVISIONED",
        files={k:build.sha(v[0]) for k,v in ram.items()},
        generated={k:sha(folder/k) for k in (*old["generated"],*OVERLAY,*extra)},sources=[pin(p) for p in sources])
    return publish(folder/"build-sk02.json",info)


if __name__=="__main__":
    os.umask(0o077)
    configure()
    mode, label = sys.argv[1:]
    root = DEST if mode=="board" else LAB
    root.mkdir(mode=0o700,exist_ok=True)
    path = root/label
    require(path.parent==root and path.resolve()==path,"indirect destination")
    print(construct(path,mode)["sha256"])
