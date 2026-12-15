"""Inventory the two unregistered private packages. No D0 or F1 commands."""
from pathlib import Path
import hashlib
import json

if __package__:
    from . import build_long as b, wire, plan
else:
    import build_long as b
    import wire
    import plan

from s22plus_native_records_v3 import read,verify
from s22plus_wifi_odin_preflight_v1 import verify_evidence
from mainline.s22plus_wdt_h0 import station_runtime
import s22plus_autonomous_cycle_v1 as cycle
import s22plus_autonomous_inspect_v1 as inspect

require=wire.require
EXPECTED={"pilot":"1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433",
          "envelope1":"1eea2617310f13fd4d8c47ea53414c2aaed81058ba112ced189180c9e6b85769"}


def inspect_package(name,ap_sha):
    """Check a pinned H0 board independently of any live admission decision."""
    folder=b.ROOT/name
    require(folder.parent==b.ROOT and folder.resolve(strict=True)==folder and
            (folder/"build/board").resolve(strict=True)==folder/"build/board","indirect board")
    board=folder/"build/board"
    info=read(board/"build.json")
    image=read(board/"image.json")
    require(not any(info[k] for k in ("vm","sealed","device_actions")) and
            not any(image[k] for k in ("authority","physical")) and
            not any((folder/f).exists() for f in ("delivery.json","session-release.json")),
            "Not an isolated H0 package")
    ap=verify(image["ap"],maximum=128<<20)
    require(ap==board/"AP.tar.md5" and image["ap"]["sha256"]==ap_sha,"AP binding changed")
    for part in ("pack-a","pack-b"):
        require(b.old.digest(folder/"pack-scratch/package"/part/"odin4/AP.tar.md5")==ap_sha,
                "repeat build differs")
    require(read(board/"loader-tests/result.json")["status"]=="PASS_H0_ACTUAL_ARM64_LOADER" and
            read(board/"entry-tests/result.json")["status"]=="PASS_H0_QEMU_ACTUAL_EXCEPTION_LEVELS",
            "loader tests")
    proof=read(folder/"odin/result.json")
    verify_evidence(cycle.ROOT,image["ap"],proof)
    require(not proof["device_actions"] and proof["status"]=="ODIN_ACCEPTED_AP_NO_DEVICE",
            "wrong parser outcome")
    tools=read(board/"station-tools.json")
    require([(r["loader_present"],r["tool"],r["exit_status"]) for r in tools]==
            [(flag,tool,0 if flag else 255) for flag in (False,True) for tool in station_runtime.TOOLS],
            "station tool mismatch")
    inputs={k:verify(image[k],maximum=128<<20) for k in ("kernel","dtb","initramfs")}
    manifest={"_ap":ap,"_init":board/"init","ap_sha256":ap_sha,
              **{"_"+k:path for k,path in inputs.items()}}
    check=cycle.Cycle().inspect(manifest)
    require(not check["payload"] and not check["binding"] and
            check["facts"]["boot_ramdisk"]=="RETAINED_BASE_RAMDISK" and
            info["kernel"]==image["kernel"]["sha256"]==b.KERNEL_SHA and
            info["board_dtb"]==image["dtb"]["sha256"] and info["initramfs"]==image["initramfs"]["sha256"],
            "image layout or retained ramdisk")
    entries=check["entries"]
    members={e["name"]:e["data"] for e in entries}
    require(len(members)==len(entries) and not {"disk.ko","fixture.ko","station-fixture","identity/client.key"}
            .intersection(members),"mock/duplicate or private client material")
    for file,receipt in image["runtime"].items():
        require(verify(receipt,maximum=128<<20).read_bytes()==members[file] and
                receipt["sha256"]==info["components"][file],"runtime mismatch")
    for filename,secret in (("identity/binding","binding"),("wifi.key","wifi.key"),
                           ("identity/client.crt","client.crt"),("identity/server.key","server.key"),
                           ("identity/server.crt","server.crt")):
        require(members[filename]==(board/"keys"/secret).read_bytes(),"credential mismatch")
    identities={}
    for path,data in check["files"]:
        for offset,elf in inspect.elf_modules(data):
            names,unresolved=cycle.modinfo_names(elf)
            require(len(names)==1 and not unresolved,"ambiguous module")
            identities.setdefault((names.pop(),hashlib.sha256(elf).hexdigest()),[]).append(path)
    for module,pins in cycle.WATCHDOG_MODULES.items():
        require(any(n==module and sha in pins for n,sha in identities),"watchdog module pin")
    profile=cycle.sustained_profile(entries)
    admitted=cycle.admission_consistent(identities,profile,entries)
    return dict(package=name,ap=ap_sha,image=info["initramfs"],init=info["components"]["init"],
                transport=info["components"]["transport"],entries=len(entries),modules=len(identities),
                odin=proof["status"],loader_ok=True,watchdog_pins=True,
                v1_storage_profile_admitted=admitted,operational=False,device_actions=0,authority=False)


def check(name):
    result=inspect_package(name,EXPECTED[name])
    require(not result["v1_storage_profile_admitted"],"reinspect changed live policy before using this report")
    return result


if __name__=="__main__":
    print(json.dumps([check(n) for n in EXPECTED],indent=2))
