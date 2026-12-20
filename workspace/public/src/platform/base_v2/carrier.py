"""Package the externally provisioned board, with the final private AP pathname."""
import functools
import os
from pathlib import Path
import sys

from provision import ACM, BOARD_SECONDS, DONORS, DEST, HERE, base, sk, l1, duration, pin, publish, read, require, sha, verify, configure
from external import MAIN, LIMIT
from package_l0 import pkg, prepare_l1, TOOLS
from stage_delivery import copy_private

WORK=DEST/"carrier"


def runtime(board):
    info=read(board/"build-sk02.json")
    require(not info["vm"] and info["credentials"]=="PROVISIONED" and
            info["duration"]==BOARD_SECONDS and info["scale"]==1 and info["wire"]=="BV21" and
            info["donor"]["sha256"]==DONORS["board"]
            and sha(l1.IMAGE)==info["kernel"] and sha(base.DTB)==info["dtb"] and
            sha(board/"transport")==info["transport"] and sha(board/"init")==info["init"] and
            sha(board/"init.cpio.gz")==info["archive"],"BV2 carrier mismatch")
    for source in info["sources"]:
        verify(source)
    for name,digest in info["generated"].items():
        require(sha(board/name)==digest,"rendered input drift")
    return dict(kernel=pkg.big(l1.IMAGE),dtb=pkg.big(base.DTB),init=pkg.big(board/"init"),
                initramfs=pkg.big(board/"init.cpio.gz"),transport=pkg.big(board/"transport"))


def package(stage, board):
    configure()
    require(board.parent==DEST and board.resolve()==board,"private board")
    files=runtime(board)
    pkg.IN=sk.IN
    for harness in (pkg.build_loader,pkg.qualify_loader,pkg.loader_entry_vm,pkg.package_loader):
        harness.ROOT=base.ROOT if ACM else MAIN
    if ACM:
        # ACM never invokes a transport executable, including offline parse.
        require(stage in ("loader", "pack", "inspect"), "ACM host stages only")
    if stage=="loader":
        WORK.mkdir(mode=0o700)
        if ACM:
            from acm.package import prepare
            prep,case=prepare(WORK,files)
        else:
            prep,case=prepare_l1(WORK,files)
        pkg.build_loader.build(base.OUT/"s22plus-mainline-canary-h0-20261027-1",prep,case,
                               WORK/"loader",kernel_label="session")
        pkg.qualify_loader.qualify(WORK/"loader",WORK/"loader-tests")
    elif stage=="pack":
        gdb=TOOLS/"gdb-deps/root/usr/bin/gdb-multiarch"
        require(sha(gdb)=="450401555504d3cd80e67a1a4b993e7e5b830f5d7a129153a29b01459b102039","entry helper")
        pkg.loader_entry_vm.qualify(WORK/"loader",gdb,WORK/"entry-tests")
        pkg.package_loader.package(WORK/"loader",WORK/"loader-tests",WORK/"entry-tests",WORK/"package")
    elif stage=="parse" or (ACM and stage=="inspect"):
        pkg.Cycle=functools.partial(pkg.Cycle,MAIN)
        packed,network=pkg.inspect(WORK,files)
        boot=read(WORK/"package/result.json")["copies"][0]["boot"]
        require(pkg.usb_identity.unpack_boot(verify(packed,maximum=LIMIT).read_bytes())["image_sha256"]==
                boot["sha256"]==sha(verify(boot,maximum=LIMIT)),"BOOT differs")
        ap=copy_private(packed,WORK/"AP.tar.md5")
        files["kernel"]=copy_private(files["kernel"],WORK/"Image")
        if ACM:
            evidence=dict(odin=None, isolation=None)
        else:
            tool=copy_private(pin(sk.IN/"odin_bwrap.py"),WORK/"odin_bwrap.py")
            require(tool["sha256"]==sk.PINS["odin_bwrap.py"],"isolated parser")
            sys.path.insert(0,str(WORK))
            import odin_bwrap
            require(pin(Path(odin_bwrap.__file__))==tool,"wrong harness")
            path=WORK/"odin"
            path.mkdir(mode=0o700)
            result=odin_bwrap.qualify(MAIN,ap,path)
            pkg.verify_evidence(MAIN,ap,result)
            evidence=dict(odin=publish(path/"result.json",result),isolation=pin(path/"isolation.json"))
        proof=dict(ap=ap,boot=boot,member=pkg.member_receipt(ap),network=network,runtime_sources=files,
                   loader=[pin(WORK/n/"result.json") for n in ("loader","loader-tests","entry-tests","package")],
                   **evidence,
                   source=pin(HERE/"carrier.py"),build=pin(board/"build-sk02.json"),authority=False,device_actions=0)
        print("BOOT",boot["sha256"],"AP",ap["sha256"],"carrier",publish(WORK/"carrier.json",proof)["sha256"])
    else:
        raise ValueError("loader, pack or parse required")


if __name__=="__main__":
    os.umask(0o077)
    package(sys.argv[1],DEST/sys.argv[2])
