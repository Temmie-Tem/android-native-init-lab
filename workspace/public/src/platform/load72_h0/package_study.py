"""Build the normal BOOT-only carrier and local, unregistered lean delivery."""
import os
from pathlib import Path
import sys

from images import HOME, INPUT, ROOT, PROFILES, base, read, require, sha, publish, inputs
sys.path.insert(0, str(HOME/"tools/python-deps"))
from acm import package as acm
from acm.package import pkg, layout, pin, verify
from stage_delivery import copy_private


def runtime(mode):
    board = HOME/("board-"+mode)
    build = read(board/"build.json")
    require(not build["vm"] and (build["study"],build["duration"]) == PROFILES[mode]
            and build["init"] == sha(board/"init") and build["archive"] == sha(board/"init.cpio.gz")
            and build["kernel"] == sha(INPUT/"kernel"), "board identity")
    return dict(kernel=pkg.big(INPUT/"kernel"),dtb=pkg.big(INPUT/"dtb"),
                initramfs=pkg.big(board/"init.cpio.gz"),init=pkg.big(board/"init"),
                transport=pkg.big(board/"transport"))


def loader(dest, files):
    dest.mkdir(mode=0o700)
    acm.IMAGE = INPUT/"kernel"
    acm.KERNEL = HOME/"kbuild/kernel"
    prep, case = acm.prepare(dest,files)
    pkg.build_loader.build(HOME/"canary", prep, case, dest/"loader", kernel_label="session")
    pkg.qualify_loader.qualify(dest/"loader",dest/"loader-tests")


def entry(dest):
    gdb = HOME/"tools/gdb-deps/root/usr/bin/gdb-multiarch"
    require(sha(gdb) == "450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039", "GDB")
    pkg.loader_entry_vm.qualify(dest/"loader",gdb,dest/"entry-tests")


def deliver(mode, dest, files):
    board = HOME/("board-"+mode)
    a,b = read(dest/"package/result.json")["copies"]
    require(a["ap"]["sha256"]==b["ap"]["sha256"] and a["boot"]["sha256"]==b["boot"]["sha256"],
            "inconsistent packages")
    folder = HOME/("delivery-"+mode)
    folder.mkdir(mode=0o700)
    def copy(ref, name):
        return copy_private(ref,folder/name)
    old = inputs()
    ap, boot = copy(a["ap"],"AP.tar.md5"), copy(a["boot"],"boot.img")
    actual = pkg.usb_identity.unpack_boot(verify(ap,maximum=pkg.LIMIT).read_bytes())
    for k in ("kernel","dtb","initramfs"):
        require(actual["kernel"].count(verify(files[k],maximum=pkg.LIMIT).read_bytes())==1,
                "loader payload "+k)
    report = layout.final_ap(dict(ap=ap,boot=boot,runtime_sources=files),actual)
    network = pkg.usb_identity.packaged_inputs(dict(ap=ap,runtime_sources=files),
                                               (base.DONOR/"inputs/station/board.inc").read_text())
    require(network==old["network"],"ACM/NCM identity drift")
    credentials = {k:copy(v,k) for k,v in old["credentials"].items()}
    ram = base.sk.unpack((board/"init.cpio.gz").read_bytes())
    require("identity/client.key" not in ram and ram["wifi.key"][0]==verify(old["wifi_key"]).read_bytes()
            and ram["identity/binding"][0]==(board/"binding").read_bytes()
            and all(ram["identity/"+k][0]==verify(ref).read_bytes() for k,ref in credentials.items()
                    if k!="client.key"), "wrong station identity")
    study, duration = PROFILES[mode]
    value = dict(schema="s22plus-ram-soak-v1",variant="BV21",study=study,acm=True,
                 duration=duration,return_seconds=duration+1600,authority=False,device_actions=0,
                 ap=ap,boot=boot,member=pkg.member_receipt(ap),network=network,runtime_sources=files,
                 port=old["port"],control_port=old["control_port"],lan_plan=old["lan_plan"],
                 lan_identity=copy(old["lan_identity"],"lan.json"),credentials=credentials,
                 wifi_key=copy(old["wifi_key"],"wifi.key"),binding=copy(pin(board/"binding"),"binding"))
    publish(folder/"delivery.json",value)
    print(study, report["members"], "BOOT",boot["sha256"],"AP",ap["sha256"])


if __name__ == "__main__":
    os.umask(0o077)
    os.environ.update(TMPDIR=str(HOME),GIT_OPTIONAL_LOCKS="0",DEBUGINFOD_URLS="")
    stage, mode = sys.argv[1:]
    require(mode in PROFILES and stage in ("loader","entry","pack","deliver"), "stage")
    dest = HOME/("carrier-"+mode)
    if stage == "loader":
        loader(dest,runtime(mode))
    elif stage == "entry":
        entry(dest)
    elif stage == "pack":
        pkg.package_loader.package(dest/"loader",dest/"loader-tests",dest/"entry-tests",dest/"package")
    else:
        deliver(mode,dest,runtime(mode))
