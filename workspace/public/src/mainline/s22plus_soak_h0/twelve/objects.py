"""Offline, unregistered FYG8 derivatives. Never import or invoke a live task."""
from pathlib import Path
import json
import os
import shutil
import sys

if __package__:
    from . import build_long as gen, plan
else:
    import build_long as gen
    import plan

old=gen.old
checked=gen.checked
UFS_SRC=gen.model.PRIOR/"s22plus-apt-handset-h0-flip0CGm/storage-r2/module"


def storage(folder,p):
    receipt=json.loads(checked(old.TEN/"ufs-build-check.json",
        "14c44234fc13eb587e3c79913e9dc15ab55b55ceb357fe38bef7f601b05df5eb"))
    header="m4_window_controller.h"
    folder.mkdir()
    for name,h in receipt["inputs"].items():
        if Path(name).name!=name:
            raise ValueError("Input name")
        raw=checked(UFS_SRC/name,h)
        if name==header:
            raw=checked(old.TEN/"storage"/name,
                "4097c46563b352146f3dbd2db44a1b4735c8be18e5dd8bad8661590612da4dcb")
        (folder/name).write_bytes(raw)
    if "G0Q_NATIVE_WRITE" in (folder/"Kbuild").read_text():
        raise ValueError("Unexpected media write mode")
    ko=folder/"g0q_ml030.ko"
    # Reproduce the admitted module with its actual original SMP headers.
    k=gen.model.PRIOR/"s22plus-usb-backup-image-h0-20261204-1/kbuild"
    checked(k/".config","e382dd2b8bd0dc9bca801d554ebb0c6174d0e44fd4d1e30606be18862dcabe4c")
    checked(k/"Module.symvers","eaf22fbc4ae9ea2578029ebce876e1bb714c6ed999696eb6ac9f4ac2a1ffa280")
    cmd=["make","-s","-j6","-C",(k/"source").resolve(),f"O={k}",
         f"M={folder}","ARCH=arm64","CROSS_COMPILE=aarch64-linux-gnu-","LOCALVERSION=","modules"]
    old.run(cmd)
    checked(ko,receipt["rebuilt"]["ten"])
    print("Reproduced unmodified read-only storage object",flush=True)
    original=(folder/header).read_text()
    (folder/header).write_text(gen.change(original,"M4_READBACK ? 805ULL : 555ULL",
        f'M4_READBACK ? {p.limits()["seal"]}ULL : 555ULL'))
    old.run(cmd)
    if old.digest(ko)==receipt["rebuilt"]["ten"]:
        raise ValueError("Storage object unchanged")
    return ko


def gauge(folder,p):
    base=gen.REFERENCE/"meter"
    folder.mkdir()
    for name in ("telemetry_core.h","pc_power_overlay.h","Makefile"):
        shutil.copyfile(base/name,folder/name)
    src=checked(base/"pc_service_power.c",
        "5360a1be9152c61818e761b6a749dd8e7087c827f15e0fb8672831e65b590cbd").decode()
    path=folder/"pc_service_power.c"
    path.write_text(src)
    ko=old.module(folder,gen.REFERENCE/"kernel")
    checked(ko,"7fcf75a8d92157b82a602e061eae2e7987619c29ccd3d4feffa9e6593c64bad2")
    path.write_text(gen.change(src,"#define SAMPLE_COUNT 4\n#define LAST_SAMPLE_MS 750000",
        f'#define SAMPLE_COUNT {p.counts()["battery"]}\n#define LAST_SAMPLE_MS {p.limits()["meter"]}000'))
    return old.module(folder,gen.REFERENCE/"kernel")


def prepare(dest):
    p=plan.Plan("full")
    dest=dest.resolve()
    if not __debug__ or not dest.is_relative_to(gen.ROOT.resolve()) or dest.exists():
        raise ValueError("Expected a fresh private offline build")
    os.umask(0o077)
    dest.mkdir()
    gen.compile_init(dest,p,False)
    src=checked(gen.base.HERE/"sustain-dhcp.sh",
        "901dd3ec46af185b2b25fe56e1f00fcd96a303b45dfd2b8814597e6054648301").decode()
    (dest/"lease").write_text(gen.change(src,'"$lease" -ge 825',f'"$lease" -ge {plan.LAST_RESET}'))
    meter=gauge(dest/"meter",p)
    media=storage(dest/"storage",p)
    parts={k:old.digest(f) for k,f in {"init":dest/"init","transport":dest/"transport",
           "pc-power/pc_service_power.ko":meter,"g0q_ml030.ko":media,"network/lease":dest/"lease"}.items()}
    info=dict(stage="H0",authority=False,device_actions=0,profile=p.name,limits=p.limits(),
              components=parts)
    (dest/"objects.json").write_text(json.dumps(info,indent=2)+"\n")
    print("Built non-enrolled ARM64 and kernel objects",flush=True)


if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Expected new private directory")
    prepare(Path(sys.argv[1]))
