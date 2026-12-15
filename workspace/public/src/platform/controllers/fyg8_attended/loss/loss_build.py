"""Produce fresh offline loss-study VM and handset artifacts. No dispatch."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
SRC = ROOT/"workspace/public/src"
SOAK = SRC/"mainline/s22plus_soak_h0"
SESSION = SRC/"mainline/s22plus_wdt_h0/session"
sys.path[:0] = list(map(str, (SRC, SRC/"scripts/revalidation", SOAK, SESSION)))
import completion_service_vm as vm
from twelve import inspect_boards
from s22plus_native_records_v3 import require

base = vm.base
build = vm.build
old = vm.model.PRIOR/"s22plus-soak-12h-h0-20261214/pilot"
checks = vm.model.PRIOR/"s22plus-fyg8-v2-enroll-20261216/rebuild"
change = build.replace
checked = vm.model.checked
digest = build.digest


def guardian():
    src = build.guardian_source()
    require(src == checked(checks/"guard/io.c",
        "ae1f631d1c63077e03275efc0630dbef6281c2c5cee4ee1ae267a3c8300a3e04").decode(), "guardian baseline")
    start = src.index("static int sample_current(")
    end = src.index("static void return_owner(", start)
    original = src[start:end]
    anchor = "static void observe_completions(int fd, pid_t parent)"
    src = change(src, anchor, (HERE/"interruption.inc").read_text()+"\n"+anchor)
    src = change(src, '    for (;;) {\n        char request, buf[32];',
                 '    int observed = 0;\n    for (;;) {\n        char request, buf[32];')
    src = change(src, """        if (close(f) || n<=0 || n>21 ||
            send(3,buf,n,MSG_DONTWAIT|MSG_NOSIGNAL)!=n) _exit(84);""",
                 """        if (close(f) || n<=0 || n>21) _exit(84);
        if (observed && atomic_load(loss_stage) == LOSS_ARMED &&
            fresh_completion(buf,(size_t)n,now_ms()) && loss_commit()) {
            /* Skip exactly this reply. Stay alive on recv, not a HUP. */
            continue;
        }
        if (send(3,buf,n,MSG_DONTWAIT|MSG_NOSIGNAL)!=n) _exit(84);
        observed=1;""")
    src = change(src, "if (getpid()!=1 || return_armed || now_ms()>=M4_FALLBACK_MS)",
                 "if (getpid()!=1 || return_armed || now_ms()>=M4_FALLBACK_MS || !loss_prepare())")
    require(src.count(original)==1 and src.count("if (!sample_current(&observer,timer)) break;")==1,
            "guardian check changed")
    return src


def owner(source):
    marker = "static int exercise(int ctl)"
    source=change(source,marker,(HERE/"complete.inc").read_text()+"\n"+marker)
    key = "    const unsigned char done=255;"
    return change(source, key, """    extern int loss_after_seal(void);
    if (pending.ping || power_fault || experiment.error || readings != 4 ||
        !perf_seen || perf_status != 3 || health_checks != 180 ||
        !loss_complete(&perf.trace) || !loss_after_seal() || !in_window(previous,now_ms()) || now_ms()>=RUN_LIMIT) return 6;
#ifdef BACKUP_VM
    dprintf(2,"LOSS_COMMITTED ms=%llu checks=%u meters=%u\\n",
            (unsigned long long)now_ms(),health_checks,readings);
#endif
""" + key)


def vm_source(source, guard):
    return traced(vm.guard_service(source, guard))


def traced(s):
    s = change(s,"    if (poll(p,2,(int)(1000-(now-before)))!=1 || p[0].revents ||",
               """    int loss_rc=poll(p,2,(int)(1000-(now-before)));
    if (loss_rc==0 && atomic_load(loss_stage)==LOSS_DROPPED)
        dprintf(2,"LOSS_TIMEOUT before=%llu after=%llu\\n",
                (unsigned long long)before,(unsigned long long)now_ms());
    if (loss_rc!=1 || p[0].revents ||""")
    return s


def compile_board(out):
    dest = out/"board"
    io = out/"io"
    io.mkdir()
    for f in ("board.inc","m4_donor_peer.inc","m4_partition.inc"):
        shutil.copyfile(checks/"guard"/f,io/f)
    (io/"io.c").write_text(guardian())
    cc = ["aarch64-linux-gnu-gcc","-O2","-ffunction-sections","-fdata-sections","-Wall","-Wno-unused-function"]
    includes = [item for path in build.INCLUDES for item in ("-I",path)]
    build.run([*cc,"-Werror=implicit-function-declaration","-I",io,*includes,"-c",io/"io.c","-o",io/"io.o"])
    old_owner=checked(old/"build/board/owner.c","4f77d61f98d685d536ae8f9f0bd01be1108f2a2c1ffa9e4276a11c88b653ff54")
    require((dest/"owner.c").read_bytes()==old_owner and
            (dest/"debian/service.c").read_bytes()==checked(old/"build/board/debian/service.c",
            "2899c1007b6e14afaee4f7c2a11a334fed852c6538aec5d243b7aeb5e04f9928"),"unexpected owner or service")
    (dest/"owner.c").write_text(owner(old_owner.decode()))
    for name in ("init1","init2"):
        build.run([*cc,"-std=gnu11","-static","-s","-Wl,--gc-sections","-Werror","-Wno-misleading-indentation",
                   *includes,dest/"debian/service.c",dest/"owner.c",io/"io.o","-o",io/name])
    require((io/"init1").read_bytes()==(io/"init2").read_bytes(), "nonreproducible board")
    shutil.copyfile(io/"init1",dest/"init")


def assemble(out, virtual, *, late_error=False):
    # Reuse the qualified generator for credentials, network, disk and services.
    # Only the observers and final publication condition differ from pilot 01.
    require(__debug__ and out.is_relative_to(vm.model.PRIOR.resolve()),"private H0 output only")
    require(not late_error or virtual, "late failure is a VM fixture only")
    dest = out/("vm" if virtual else "board")
    require(not dest.exists(),"fresh output required")
    original = base.cpu_source
    def sources(s,cpu,is_vm,is_owner):
        require(is_vm == virtual and cpu=="lan180","wrong profile")
        raw=original(s,cpu,is_vm,is_owner)
        if is_owner:
            raw=vm.interleave.integrate(raw,virtual)
            return owner(vm.guard_meter(raw)) if virtual else raw
        if late_error:
            require("#define BACKUP_VM" in raw, "VM fixture only")
            key = "if(i==finish){cpu_join();TRACE.end=uptime_ms();cpu_irqs(1);}"
            raw=change(raw,key,key+"""
        if(i==finish){cpu_stop(89);dprintf(2,"VM_FINAL_ERROR tick=%u\\n",i);}""")
        return vm_source(raw,guardian()) if virtual else raw
    checked(base.R4/"cpio_model.py","f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a")
    sys.path.insert(0,str(base.R4))
    import cpio_model as cp
    archive=cp.archive
    rows=[]
    def collect(entries):
        if virtual:
            module=checked(old/"build/fixture/pc_service_power.ko",
                "bbe3978f4aef6f4541e735b33bcf96f1ff572ebcac2cd4159d22ae10dfb21492")
            require("disk.ko" in entries and "fixture.ko" not in entries and
                    "g0q_ml030.ko" not in entries and "station-fixture" in entries,"unexpected fixture")
            entries["fixture.ko"]=(module,stat.S_IFREG|0o400,0,0,0)
        rows.append(dict(entries))
        return archive(entries)
    base.cpu_source=sources
    cp.archive=collect
    try:
        base.build(dest,virtual,idle_mode="deep",performance="current",cpu="lan180")
    finally:
        base.cpu_source=original
        cp.archive=archive
    require(len(rows)==1,"archive count")
    entries=rows[0]
    meta=dest/"build.json"
    info=json.loads(meta.read_bytes())
    require(info["vm"] is virtual and not info["sealed"] and not info["device_actions"]
            and info["cpu"]=="lan180" and info["initramfs"]==digest(dest/"init.cpio.gz"),"build scope")
    if virtual:
        info["components"]["fixture.ko"]=base.sha(entries["fixture.ko"][0])
        info["mock_completion_guard"]=True
        (out/"fixture").mkdir()
        (out/"fixture/pc_service_power.ko").write_bytes(entries["fixture.ko"][0])
    else:
        compile_board(out)
        meter="pc-power/pc_service_power.ko"
        (dest/"pc_service_power.ko").write_bytes(checked(checks/"meter/pc_service_power.ko",
            "7fcf75a8d92157b82a602e061eae2e7987619c29ccd3d4feffa9e6593c64bad2"))
        for key in ("init",meter):
            blob=(dest/Path(key).name).read_bytes()
            entries[key]=(blob,*entries[key][1:])
            info["components"][key]=base.sha(blob)
        (dest/"init.cpio.gz").write_bytes(archive(entries))
        info["initramfs"]=digest(dest/"init.cpio.gz")
    info["guardian_loss"]="sealed-disarmed-single-reply-v1"
    meta.write_text(json.dumps(info,indent=2)+"\n")
    print(dest.name,info["components"]["init"],flush=True)


if __name__=="__main__":
    os.umask(0o077)
    require(sys.argv[1] in ("vm","board","late-vm") and len(sys.argv)==3,"expected vm|board NEW_PATH")
    assemble(Path(sys.argv[2]).resolve(),sys.argv[1]!="board",late_error=sys.argv[1]=="late-vm")
