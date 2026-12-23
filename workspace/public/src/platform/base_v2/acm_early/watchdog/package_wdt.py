"""Build a single private BOOT-only AP. No enrollment or connected commands."""
import os
from pathlib import Path
import shutil
import sys

from early_build import (ARMED_FINISH, HERE, IMAGE, KERNEL, OUT, PRIVATE, SEALED, compile_init, pin,
                         prepare, publish, read, require, sha, sk)
from acm import package as acm
from s22plus_native_records_v3 import verify

BOARD = OUT/"board"
DELIVERY = OUT/"delivery"
BASE = PRIVATE/"outputs/s22plus-mainline-canary-h0-20261027-1"


def build():
    require(sha(SEALED/"delivery.json")=="de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648",
            "early ACM delivery drift")
    old = read(SEALED/"delivery.json")
    info, ram = prepare(BOARD)
    cmd = compile_init(BOARD, 1800)
    DELIVERY.mkdir(mode=0o700)
    for name in ("kernel","dtb","transport"):
        shutil.copyfile(verify(old["runtime_sources"][name],maximum=acm.pkg.LIMIT), DELIVERY/name)
    require(sha(DELIVERY/"kernel")==sha(KERNEL/"arch/arm64/boot/Image")==IMAGE and
            sha(KERNEL/".config")==info["config"] and sha(DELIVERY/"dtb")==info["dtb"] and
            (DELIVERY/"transport").read_bytes()==ram["transport"][0], "runtime drift")
    require("identity/client.key" not in ram, "host key in candidate")
    for name,ref in old["credentials"].items():
        shutil.copyfile(verify(ref), DELIVERY/name)
        if name!="client.key":
            require((DELIVERY/name).read_bytes()==ram["identity/"+name][0], "TLS drift")
    shutil.copyfile(verify(old["lan_identity"]),DELIVERY/"lan_identity.json")
    changes = {"init":"init", "identity/binding":"binding", "wifi.key":"wifi.key"}
    shutil.copyfile(BOARD/"init",DELIVERY/"init")
    for name,file in changes.items():
        if name!="init":
            (DELIVERY/file).write_bytes(os.urandom(32))
        ram[name]=((DELIVERY/file).read_bytes(),*ram[name][1:])
    archive = sk.archive(ram)
    require(sk.unpack(archive)==ram, "noncanonical initramfs")
    prior = sk.unpack(verify(old["runtime_sources"]["initramfs"],maximum=acm.pkg.LIMIT).read_bytes())
    require(list(prior)==list(ram) and all(prior[n][1:]==ram[n][1:] for n in ram)
            and {n for n in ram if prior[n]!=ram[n]}==set(changes), "unexpected archive delta")
    (DELIVERY/"initramfs").write_bytes(archive)
    runtime = {n:acm.pkg.big(DELIVERY/n) for n in old["runtime_sources"]}
    acm.KERNEL,acm.IMAGE=KERNEL,KERNEL/"arch/arm64/boot/Image"
    prep,case=acm.prepare(BOARD,runtime)
    acm.pkg.build_loader.build(BASE,prep,case,BOARD/"loader",kernel_label="session")
    value={n:old[n] for n in ("schema","variant","duration","acm","network","lan_plan","port","control_port")}
    require(value["duration"]==1800 and value["variant"]=="BV21" and value["acm"] is True, "wrong service")
    from armed_finish import STUDY
    value.update(study=STUDY if ARMED_FINISH else "BV2-EARLY-WDT-30M", authority=False, device_actions=0, runtime_sources=runtime,
                 credentials={n:pin(DELIVERY/n) for n in old["credentials"]},
                 lan_identity=pin(DELIVERY/"lan_identity.json"), binding=pin(DELIVERY/"binding"),
                 wifi_key=pin(DELIVERY/"wifi.key"))
    publish(BOARD/"build.json",dict(inputs=value, command=cmd, donor=pin(SEALED/"delivery.json"),
            sources=[pin(HERE/f) for f in ("early_wdt.inc","early_build.py","package_wdt.py","armed_finish.py")],
            generated={n:sha(BOARD/n) for n in (*info["generated"],"early_wdt.inc")}, delta=list(changes)))


def finish():
    # Use the original no-RDX-change packager exactly once.
    sys.path.insert(0,str(HERE.parents[1]/"dtmem"))
    import pair
    pair.OUT=OUT
    for src, dest in [("tools/magisk-v30.7/magiskboot",sk.OUT.parent/"tools/magisk-v30.7/magiskboot"),
                      ("outputs/s22plus_magisk_root_boot_only/boot.img",sk.OUT/"s22plus_magisk_root_boot_only/boot.img"),
                      ("tools/lz4/root/usr/bin/lz4",OUT/"tools/lz4")]:
        dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not dest.exists():
            shutil.copy2(PRIVATE/src,dest)
    loader=BOARD/"loader/source/uniLoader"
    require(sha(loader)==read(BOARD/"loader/result.json")["loader"]["sha256"],"loader drift")
    value=read(BOARD/"build.json")["inputs"]
    member=pair.package(BOARD,DELIVERY)
    value.update(member=member,ap=acm.pkg.big(DELIVERY/"AP.tar.md5"),boot=acm.pkg.big(DELIVERY/"boot.img"))
    actual=acm.pkg.usb_identity.unpack_boot((DELIVERY/"AP.tar.md5").read_bytes())
    require(actual["kernel"]==loader.read_bytes(), "embedded loader mismatch")
    for name in ("kernel","dtb","initramfs"):
        raw=verify(value["runtime_sources"][name],maximum=acm.pkg.LIMIT).read_bytes()
        require(actual["kernel"].count(raw)==1, "embedded "+name)
    header=(BOARD/"board.inc").read_text()
    acm.pkg.usb_identity.require_match(value["network"], acm.pkg.usb_identity.packaged_inputs(value,header))
    print(acm.layout.final_ap(value,actual))
    print(publish(DELIVERY/"delivery.json",value)["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    os.environ.update(TMPDIR=str(OUT), GIT_OPTIONAL_LOCKS="0", DEBUGINFOD_URLS="")
    {"build":build, "finish":finish}[sys.argv[1]]()
