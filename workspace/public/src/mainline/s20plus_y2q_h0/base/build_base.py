"""Offline y2q derivative. Run setup, build, package, audit, then fixtures."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import sys

HERE = Path(__file__).resolve().parent
SSH = HERE.parent / "usb-ssh"
sys.path.insert(0, str(SSH))
import build_ssh as ref
from build_ssh import local_adapter, read, run, sha, paths

D = ref.BASE.parent / "s20plus-y2q-usb-ssh-base-20261223"
# Keep both run-4 input pins. Replace only the resolved output pins in this process.
PINS = {
    "board": ("8300acb212fc6ea31d85ffec96224684b7ae5b827e30d5df14197168ac973dd1", 6356992),
    "model": ("5482d04630adcd6f0ad7f506f8a3445dcfcab35099f8b7141417ead66428985b", 6881280),
}
for key, (digest, extent) in PINS.items():
    ref.PINS[key] = (ref.PINS[key][0], digest, extent)

def setup():
    ref.setup(D)
    for mode in PINS:
        run("bash", HERE/"configure.sh", D, mode, "olddefconfig")
        read(paths(D, mode)[1]/".config", PINS[mode][0])


def customize(c):
    path = c / "return.h"
    src = read(path, "c4385aeb25cf7ab8c0fa3ce9990b1f1e43d1ffb8761062520b6f919d36c21933").decode()
    src = src.replace("static unsigned configured;", "#include <signal.h>\n#include <sys/mman.h>\nstatic unsigned configured, *thermal_state;")
    src = src.replace("    return clone(", """    thermal_state = mmap(NULL, sizeof *thermal_state, PROT_READ | PROT_WRITE,
                         MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (thermal_state == MAP_FAILED) return ENOMEM;
    return clone(""")
    init = c/"init.c"
    original = read(init, "d21c2e6646c63d52e59bb1b2e16e4a2950edd7ff6046119dd4e611da8816d2a5").decode()
    init.write_text(original.replace("    mount_runtime();", """    mount_runtime();
    while (!__atomic_load_n(thermal_state, __ATOMIC_ACQUIRE)) usleep(10000);
    if (__atomic_load_n(thermal_state, __ATOMIC_ACQUIRE) != 1) park("ADMISSION_STOP", 0);"""))
    path.write_text(src[:src.index("    struct timespec until")] + (HERE/"guardian.inc").read_text()
                    + src[src.index("    int fd = open_store"):])
    s = read(SSH/"service.h", "1851240ac4cc6a0fa6c497f8f8fd6b6ca9756a27a11eaf732fb75b0df55d235b").decode()
    s = s.replace("if (!started &&", "if (!started && __atomic_load_n(thermal_state, __ATOMIC_ACQUIRE) == 1 &&")
    s = s.replace("if (setsid()", "if (__atomic_load_n(thermal_state, __ATOMIC_ACQUIRE) != 1 || setsid()")
    point = '        mount("proc",'
    assert s.count(point) == 1
    (c/"service.h").write_text(s.replace(point,
        '        mount("tmpfs", "/tmp", "tmpfs", MS_NODEV|MS_NOSUID, "size=32m,mode=1777") ||\n' + point))


def build():
    mod = local_adapter(SSH/"build_ssh.py", "6f80e71548b9d3a4d6dd2a5550378fa02d5138337467cb30e3cefaa1b0f6b08b",
                        [("    mod.prepare(c,", "    customize(c)\n    mod.prepare(c,")], dict(customize=customize))
    mod.init(D)
    for mode in PINS:
        src, obj = paths(D, mode)
        read(obj/".config", PINS[mode][0])
        for name in ("base.c", "epss.h", "heap.h"):
            shutil.copyfile(HERE/name, src/"init"/name)
        makefile = src/"init/Makefile"
        line = "obj-y += base.o\n"
        if line not in makefile.read_text():
            with makefile.open("a") as f:
                f.write("\n" + line)
        run("bash", HERE/"configure.sh", D, mode, "Image")
        image = obj/"arch/arm64/boot/Image"
        read(obj/".config", PINS[mode][0])
        run("file", image, obj/"init/base.o")
        print(mode, image.stat().st_size, struct.unpack_from("<3Q", image.read_bytes(), 8), flush=True)


def package():
    import payload
    c = D/"candidate"
    for mode, (digest, extent) in PINS.items():
        obj = paths(D, mode)[1]
        read(obj/".config", digest)
        raw = (obj/"arch/arm64/boot/Image").read_bytes()
        assert len(raw) <= extent and struct.unpack_from("<3Q", raw, 8) == (0, extent, 10)
    run("aarch64-linux-gnu-gcc", "-O2", "-static", "-s", "-Wall", "-Wextra", "-Werror",
        HERE/"bench.c", "-o", c/"ramfs/bench")
    run("file", c/"ramfs/bench")
    def extend(manifest):
        with manifest.open("a") as f:
            f.write(f"dir /tmp 0755 0 0\nfile /bin/bench {c}/ramfs/bench 0755 0 0\n")
            for name in ("ps", "ip", "top", "cp", "chmod"):
                f.write(f"slink /bin/{name} busybox 0777 0 0\n")
        return ref.archive(manifest)
    payload.ramdisk(D, extend)
    ref.package(D)


def audit():
    a = local_adapter(SSH/"audit.py", "c42936152ee401fa5e405347e05eaa1e459a144e9b1bc8ddf606b4a9e0293499",
                      [("len(entries) == 39", "len(entries) == 46"),
                       ('"init", "bin/dropbear",', '"init", "bin/bench", "bin/dropbear",')], {})
    r = a.check(D)
    for stage in (D, D.with_name("s20plus-y2q-usb-ssh-20261223")):
        pair = json.loads((stage/"packaged/pair.json").read_bytes())
        if stage == D:
            rollback = pair["archives"]["rollback"]
        else:
            assert pair["archives"]["rollback"] == rollback
    (D/"audit.json").write_text(json.dumps(r, indent=2)+"\n")
    print(r)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=["setup", "build", "package", "audit"])
    args = p.parse_args()
    if not __debug__ or D.resolve() != D:
        p.error("use a private local directory with assertions enabled")
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    globals()[args.step]()
