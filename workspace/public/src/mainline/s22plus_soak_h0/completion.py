"""Offline 180 s derivative. Build separate objects only, never an AP or delivery.

Reproduce the original meter, release owner and executable before changing
the retained inputs. The independent completion reader has no network path.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__:
    from . import rehearse as model
else:
    import rehearse as model

HERE = model.HERE
TEN = model.PRIOR / "s22plus-pc-ten-h0-20261207"
WATCH = model.PRIOR / "s22plus-pc-watch-h0-20261207"
BASE = model.PRIOR / "s22plus-nine-hour-soak-h0-20261214/meter-interleave/fixed/board"
SRC = HERE.parents[1]
KERNEL = model.PRIOR / "s22plus-performance-h0-20261214"
INCLUDES = [SRC/"mainline/s22plus_root_handoff_h0/resident", SRC/"native-init"]
OLD_INIT = "6e1276a0b8dfcaa2606528383c38848230069277264e816aa85fac00ce833a5f"
OLD_IO = "6e4e7a78582cc07ea26245a25d75bd09098ba6fba82fb0845cf16431ee80c2f8"
OLD_MODULE = "5c560d560d77d37bd539803a361d23b0707e485cd537033d52241751526061f8"


def run(args):
    subprocess.run(args, check=True, timeout=120, stdin=subprocess.DEVNULL)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Ambiguous input")
    return text.replace(old, new)


def kbuild(root):
    k = KERNEL / "kernel"
    model.checked(k/".config", "c10c95e33f7952108205a06da8f877fb60d772ff4a7ce15cfba6966320b71911")
    model.checked(k/"Module.symvers", "fb83fba46721393b3614af9d2284e7f874019ef91cf3ef1f3977888d48e77040")
    model.checked(model.KERNEL, "3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c")
    for part in ("include","scripts","arch/arm64/include"):
        shutil.copytree(k/part, root/part, symlinks=True)
    for part in (".config","Module.symvers"):
        shutil.copyfile(k/part, root/part)


def module(source, kernel):
    run(["make", "-s", "-C", KERNEL/"src", f"O={kernel}", f"M={source}", "ARCH=arm64",
         "CROSS_COMPILE=aarch64-linux-gnu-", "LOCALVERSION=", "modules"])
    result = source/"pc_service_power.ko"
    run(["file", result])
    magic = subprocess.check_output(["modinfo","-F","vermagic",result],text=True)
    if not magic.startswith("7.2.11-g0q-ram-h0 ") or "aarch64" not in magic:
        raise ValueError("Kernel ABI mismatch")
    return result


def make_meter(folder, kernel, changed):
    folder.mkdir()
    for name, sha in (("telemetry_core.h","e6ab76d07568c89e8ce84e0a09dfb35805a6b380768875a074f1175c192d43fe"),
                      ("pc_power_overlay.h","96fc7ae7bb1d59bbc17c6c8a6a73a59dd55e3db183e0fbe6d91df51344ca9be7")):
        (folder/name).write_bytes(model.checked(TEN/"module-source"/name,sha))
    if changed:
        src = model.checked(WATCH/"module-source/pc_service_power.c",
            "0d1e2353165c44b51bbe55f1b59ec011bea306d5eeafb31c5762cb87caf902d5").decode()
        # Keep the existing ten-minute latest-read ceiling and reduce the
        # maximum number of conversions to exactly the 180 s profile.
        src = replace(src, "#define SAMPLE_COUNT 2\n#define LAST_SAMPLE_MS 205000",
                      "#define SAMPLE_COUNT 4\n#define LAST_SAMPLE_MS 750000")
        flag = "PC_POWER_DAY"
    else:
        src = model.checked(TEN/"module-source/pc_service_power.c",
            "0d5af3b6d9523f8efd8b6df878290c0b8948926e2e2fd202c6dfee3e9ab7bf5e").decode()
        flag = "PC_POWER_TEN_MINUTES"
    (folder/"pc_service_power.c").write_text(src)
    (folder/"Makefile").write_text(f"obj-m += pc_service_power.o\nccflags-y += -D{flag}\n")
    return module(folder,kernel)


def guardian_source():
    s = model.checked(TEN/"io/io.c","f5b2f6e5c8d10eeb7f3e5557123a1f64c7493b693d36da4f154f71861345bea3").decode()
    head = "static void return_owner(int ready_fd)"
    s = replace(s, head, (HERE/"completed_sample.inc").read_text() + "\n" + head)
    s = replace(s,"    int normal=0;", "    int normal=0, observer=-1;")
    s = replace(s,"    close(fd);close(timer);",
                "    if (observer>=0) close(observer);\n    close(fd);close(timer);")
    return replace(s,"        int rc=poll(pollers,2,-1);",
                   "        if (!sample_current(&observer,timer)) break;\n"
                   "        int rc=poll(pollers,2,1000);\n        if (!rc) continue;")


def link(folder, changed):
    folder.mkdir()
    for name in ("board.inc","m4_donor_peer.inc","m4_partition.inc"):
        shutil.copyfile(TEN/"io"/name, folder/name)
    io = folder/"io.c"
    io.write_text(guardian_source() if changed else (TEN/"io/io.c").read_text())
    common = ["aarch64-linux-gnu-gcc","-O2","-ffunction-sections","-fdata-sections",
              "-Wall","-Wno-unused-function"]
    includes = [arg for path in INCLUDES for arg in ("-I",path)]
    run([*common,"-Werror=implicit-function-declaration","-I",folder,*includes,"-c",io,"-o",folder/"io.o"])
    run([*common,"-std=gnu11","-static","-s","-Wl,--gc-sections","-Werror","-Wno-misleading-indentation",
         *includes,BASE/"debian/service.c",BASE/"owner.c",folder/"io.o","-o",folder/"init"])
    run(["file",folder/"io.o",folder/"init"])
    return digest(folder/"io.o"),digest(folder/"init")


def build(out):
    if not out.is_relative_to(model.PRIOR.resolve()) or out.exists():
        raise ValueError("Use a fresh private outputs directory")
    os.umask(0o077)
    out.mkdir(parents=True)
    model.checked(BASE/"owner.c","4f77d61f98d685d536ae8f9f0bd01be1108f2a2c1ffa9e4276a11c88b653ff54")
    model.checked(BASE/"debian/service.c","2899c1007b6e14afaee4f7c2a11a334fed852c6538aec5d243b7aeb5e04f9928")
    model.checked(BASE/"init",OLD_INIT)
    kernel = out/"kernel"
    kbuild(kernel)
    old = link(out/"old",False)
    old_meter = make_meter(out/"old-meter",kernel,False)
    if old != (OLD_IO,OLD_INIT) or digest(old_meter) != OLD_MODULE:
        raise ValueError("Could not reproduce the original three artifacts")
    obj, init = link(out/"guard",True)
    meter = make_meter(out/"meter",kernel,True)
    if b"completed_ms" not in meter.read_bytes() or b"/sys/module/pc_service_power/completed_ms" not in (out/"guard/init").read_bytes():
        raise ValueError("Lost completion attribute or reader")
    summary = dict(stage="H0_ONLY", device_actions=0, authority=False, sealed=False,
                   cpu="lan180", reproduced=[*old,digest(old_meter)], io=obj, init=init,
                   meter=digest(meter), inputs={name:digest(HERE/name) for name in
                   ("completion.py","completed_sample.inc")})
    (out/"objects.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("Matched baseline, linked 180 s draft",init)


if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Expected one new private directory")
    build(Path(sys.argv[1]).resolve())
