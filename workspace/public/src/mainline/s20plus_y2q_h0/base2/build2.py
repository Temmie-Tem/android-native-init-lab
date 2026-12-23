"""Build the successor without changing the retained base or its pins."""
from pathlib import Path
import os
import shutil
import sys
import struct

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"base"
sys.path.insert(0, str(BASE))
import build_base as b
sys.path.insert(0, str(HERE))
from build_base import paths, read, sha, run, ref, local_adapter

D = b.D.with_name("s20plus-y2q-usb-ssh-base2-20261223")
W = D.with_name("s20plus-y2q-usb-ssh-long-20261223")
PINS = b.PINS
read(BASE/"build_base.py", "3dcc548c374224ff18e8c8d954336d442385491845060ae621162096505f27cc")
b.D = D
original = b.customize

def customize(c):
    original(c)
    hdr = c/"return.h"
    prefix = hdr.read_text().split("/* Splice into")[0]
    suffix = hdr.read_text().split("    int fd = open_store")[1]
    text = prefix.replace("static unsigned configured,", """static unsigned thermal_reason = '0', thermal_flags = ('0' << 8) | '0';
static unsigned configured,""") + (HERE/"guardian.inc").read_text() + "    int fd = open_store" + suffix
    assert text.count("    return clone(") == 1
    hdr.write_text(text.replace("    return clone(", """    __atomic_store_n(thermal_state, 1, __ATOMIC_RELEASE);
    return clone("""))
    init = c/"init.c"
    s = init.read_text()
    s = s[:s.index("    while (!__atomic_load_n(thermal_state")] + s[s.index("    publish(UDC_WAIT);"):]
    old = "        if (write(fd, marker, (size_t)len) == len)"
    assert s.count(old) == 1
    init.write_text(s.replace(old, '''        unsigned flags = __atomic_load_n(&thermal_flags, __ATOMIC_ACQUIRE);
        unsigned reason = __atomic_load_n(&thermal_reason, __ATOMIC_ACQUIRE);
        int extra = snprintf(marker + len - 1, sizeof marker - len + 1,
                             " th=%c flags=%c%c\\n", reason, flags >> 8, flags & 255);
        if (extra != 15 || len - 1 + extra >= (int)sizeof marker) park("ACM_FORMAT", 0);
        if (write(fd, marker, (size_t)(len - 1 + extra)) == len - 1 + extra)'''))

def build(root):
    mod = local_adapter(b.SSH/"build_ssh.py", "6f80e71548b9d3a4d6dd2a5550378fa02d5138337467cb30e3cefaa1b0f6b08b",
                        [("    mod.prepare(c,", "    customize(c)\n    mod.prepare(c,")], dict(customize=customize))
    mod.init(D)
    for mode in PINS:
        src, obj = paths(root, mode)
        stage, out = paths(D, mode)
        read(obj/".config", PINS[mode][0])
        if root != D:
            shutil.copyfile(stage/"init/y2q-trial-data.h", src/"init/y2q-trial-data.h")
        shutil.copyfile(HERE/"base.c", src/"init/base.c")
        shutil.copyfile(BASE/"heap.h", src/"init/heap.h")
        (src/"init/epss.h").write_bytes(read(BASE/"epss.h", "3f3bb3cab1757155a85e574c8db444a541fb11b6159421ea6d44e61a4ee657c8"))
        run("patch", "--batch", "--fuzz=0", "-p1", cwd=src/"init", input=(HERE/"epss.patch").read_bytes())
        makefile = src/"init/Makefile"
        if "obj-y += base.o" not in makefile.read_text():
            with makefile.open("a") as f:
                f.write("\nobj-y += base.o\n")
        run("bash", BASE/"configure.sh", root, mode, "Image")
        read(obj/".config", PINS[mode][0])
        image = obj/"arch/arm64/boot/Image"
        run("file", image, obj/"init/base.o")
        print(mode, image.stat().st_size, struct.unpack_from("<3Q", image.read_bytes(), 8), flush=True)
        if root != D:
            for f in (".config", "System.map", "arch/arm64/boot/Image", "vmlinux", "vmlinux.symvers"):
                (out/f).parent.mkdir(parents=True, exist_ok=True)
                if (obj/f).is_file():
                    shutil.copyfile(obj/f, out/f)

if __name__ == "__main__":
    assert __debug__ and D.resolve() == D and W.resolve() == W
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    step, = sys.argv[1:]
    if step == "setup":
        b.setup()
    elif step in ("build", "reuse"):
        build(W if step == "reuse" else D)
    elif step == "package":
        b.package()
    elif step == "audit":
        b.audit()
    else:
        raise ValueError(step)
