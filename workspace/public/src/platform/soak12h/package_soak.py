"""H0 only. Wrap the checked RAM archive with the existing loader and Odin parser."""
from pathlib import Path
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_board import HOME, IN, OUT, SRC, ROOT, CTRL, PINS, build, unpack, assemble, require, pin, publish, read, sha
TOOLS = OUT/"s22plus-mainline-loader-h0-20261028-1"
sys.path[:0] = list(map(str,(SRC/"mainline/s22plus_canary_h0",TOOLS/"python-deps",CTRL)))
import build_loader
import qualify_loader
import loader_entry_vm
import package_loader
import usb_identity
from s22plus_native_records_v3 import verify
from s22plus_mainline_smp_v1 import member_receipt
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from s22plus_autonomous_cycle_v1 import Cycle

LIMIT = 128 << 20


def big(p):
    return pin(p, maximum=LIMIT)


def retained():
    for name,digest in PINS.items():
        require(sha(IN/name)==digest, "changed "+name)
    return read(IN/"listener.json")


def inputs(board):
    info=read(board/"build-sk02.json")
    require(info["vm"] is False and info["duration"]==43200 and
            info["archive"]==sha(board/"init.cpio.gz") and info["init"]==sha(board/"init") and
            info["kernel"]==sha(build.PERF_KERNEL)==build.PERF_SHA, "board profile")
    for ref in info["sources"]:
        verify(ref)
    require(assemble(board,False)==unpack((board/"init.cpio.gz").read_bytes()),"guest reconstruction")
    runtime=dict(kernel=big(build.PERF_KERNEL),dtb=big(build.DTB),initramfs=big(board/"init.cpio.gz"),
                 init=big(board/"init"),transport=big(board/"transport"))
    donor=retained()
    require({k for k,v in runtime.items() if donor["runtime_sources"][k]["sha256"]!=v["sha256"]}
            =={"init","initramfs"}, "FYG8 station identity")
    return runtime


def prepare(dest,runtime):
    orig=IN/"station/prepared"
    require(sha(orig/"prepared.json")=="4fa98676e02f8d616a3ff694669d80ec42828dc42f015241128604813de76bb8" and
            sha(orig/"session-result.json")=="4df6e94c798d7fe628713f2f855fd55d36f242ce9331ed8aebe04198d27017ac",
            "station kernel preparation")
    setup=read(orig/"prepared.json")
    kernel=read(orig/"session-result.json")
    tree=build.PERF_KERNEL.parents[3]
    fdt=pin(OUT/"s22plus-abl-dt-d0-20261027-1/live.fdt")
    require(fdt["sha256"]==setup["live_fdt"]["sha256"] and sha(tree/".config")==setup["config_sha256"]
            and kernel["sha256"]==runtime["kernel"]["sha256"] and
            kernel["command"]["prepared_sha256"]==sha(orig/"prepared.json"), "rebase drift")
    work=dest/"prepared"
    work.mkdir()
    setup.update(kernel_build=str(tree),live_fdt=fdt)
    identity=publish(work/"prepared.json",setup)
    kernel["image"]=runtime["kernel"]["path"]
    kernel["command"]["prepared_sha256"]=identity["sha256"]
    publish(work/"session-result.json",kernel)
    case=dest/"loader-input"
    case.mkdir()
    publish(case/"result.json",dict(vm=False,dtb=runtime["dtb"],initrd_address=build_loader.INITRD,
            kernel_release=(tree/"include/config/kernel.release").read_text().strip(),
            initramfs=runtime["initramfs"],inputs=[pin(tree/".config"),runtime["init"],runtime["transport"]]))
    return work,case


def inspect(dest,runtime):
    packed=read(dest/"package/result.json")
    a,b=packed["copies"]
    ap=a["ap"]
    path=verify(ap,maximum=LIMIT)
    require(b["ap"]["sha256"]==ap["sha256"] and
            verify(b["ap"],maximum=LIMIT).read_bytes()==path.read_bytes(),"AP repeat")
    kernel=usb_identity.unpack_boot(path.read_bytes())["kernel"]
    for k in ("kernel","dtb","initramfs"):
        require(kernel.count(verify(runtime[k],maximum=LIMIT).read_bytes())==1,"loader binding "+k)
    rows=unpack(verify(runtime["initramfs"],maximum=LIMIT).read_bytes())
    report=Cycle().inspect(dict(_ap=path,ap_sha256=sha(path),
        **{"_"+k:Path(runtime[k]["path"]) for k in ("kernel","dtb","init","initramfs")}))
    require(not report["payload"] and not report["binding"] and
            report["facts"]["boot_ramdisk"]=="RETAINED_BASE_RAMDISK" and
            len(report["entries"])==len(rows) and
            all((e["data"],e["mode"])==rows[e["name"]][:2] for e in report["entries"]),
            "independent carrier inspection: "+str((report["payload"],report["binding"]))[:260])
    loader=read(dest/"loader/result.json")
    for name,n,status in (("loader-tests",20,"PASS_H0_ACTUAL_ARM64_LOADER"),
                          ("entry-tests",3,"PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS")):
        record=read(dest/name/"result.json")
        require(record["status"]==status and len(record["cases"])==n and not record["device_actions"] and
                record["loader_sha256"]==loader["loader"]["sha256"]==build.sha(kernel),"loader evidence")
    network=usb_identity.packaged_inputs(dict(ap=ap,runtime_sources=runtime),
                                         (IN/"station/board.inc").read_text())
    usb_identity.require_match(retained()["network"],network)
    return ap,network


def package(board,dest):
    require(board.parent==dest.parent==HOME and board.resolve()==board and dest.resolve()==dest,
            "direct private build")
    runtime=inputs(board)
    dest.mkdir(mode=0o700)
    prep,case=prepare(dest,runtime)
    gdb=TOOLS/"gdb-deps/root/usr/bin/gdb-multiarch"
    require(sha(gdb)=="450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039","entry helper")
    build_loader.build(OUT/"s22plus-mainline-canary-h0-20261027-1",prep,case,dest/"loader",kernel_label="session")
    qualify_loader.qualify(dest/"loader",dest/"loader-tests")
    loader_entry_vm.qualify(dest/"loader",gdb,dest/"entry-tests")
    package_loader.package(dest/"loader",dest/"loader-tests",dest/"entry-tests",dest/"package")
    finish(board,dest)


def finish(board,dest):
    runtime=inputs(board)
    ap,network=inspect(dest,runtime)
    sys.path.insert(0,str(IN))
    import odin_bwrap
    require(Path(odin_bwrap.__file__).resolve()==IN/"odin_bwrap.py" and
            sha(IN/"odin_bwrap.py")==PINS["odin_bwrap.py"], "isolated Odin harness")
    odin=dest/"odin"
    if not odin.exists():
        odin.mkdir(mode=0o700)
        result=odin_bwrap.qualify(ROOT,ap,odin)
        if not (odin/"result.json").exists():
            publish(odin/"result.json",result)
    verify_evidence(ROOT,ap,read(odin/"result.json"))
    carrier=dict(ap=ap,member=member_receipt(ap),network=network,runtime_sources=runtime,
                 loader=[pin(dest/k/"result.json") for k in ("loader","loader-tests","entry-tests","package")],
                 odin=pin(odin/"result.json"),isolation=pin(odin/"isolation.json"),
                 build=pin(board/"build-sk02.json"),source=pin(Path(__file__).resolve()),
                 authority=False, device_actions=0)
    print("carrier",publish(dest/"carrier.json",carrier)["sha256"],"AP",ap["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    require(len(sys.argv)==3,"board directory and new output")
    package(HOME/sys.argv[1],HOME/sys.argv[2])
