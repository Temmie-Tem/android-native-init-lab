"""Reuse long-off, its RAM tools and the memlat packaging hook. No vote experiment."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent/"memfix"
sys.path.insert(0, str(TOOLS))
import build_mem as app
from build_mem import prev, OFF, LONG, Z, b, local_adapter, paths, read, run, builder

read(TOOLS/"build_mem.py", "e022bcf20c70b6fe5e1e567cdbb07e21a564ea2dcdcb1dc4363ffce2f54b4419")
D = app.D.with_name("s20plus-y2q-usb-ssh-memladder-20261223")
builder.D = prev.prev.D = prev.D = b.D = D
PINS = {
    "board": ("821191519d1220f94753a3e675f9cb2424857c4f3958e067f5e07495f172f869", 6488064),
    "model": ("e21e4ad9d61278173116eddaf554948194962ed90546f52dbd30416e2a3746fa", 6881280),
}
builder.PINS = prev.PINS = prev.prev.PINS = b.PINS = PINS
for k, pin in PINS.items():
    builder.ref.PINS[k] = (builder.ref.PINS[k][0], *pin)
old_init = builder.prepare


def prepare_init(c):
    old_init(c)
    service = c/"service.h"
    raw = read(service, "4d22cc75b134eb2456448541a95dd3e8a1f579be802f07d9fd5c49f814fafba4")
    assert raw.count(b"RLIMIT_DATA, 64U") == 1
    service.write_bytes(raw.replace(b"RLIMIT_DATA, 64U", b"RLIMIT_DATA, 128U"))


def period_register():
    found = set()
    for i in range(6):
        text = (D.parents[1]/"s20-mux"/f"board-{i}.dts").read_text()
        name, = re.findall('clock_mccc = "/soc/([^"]+)"', text)
        block = text.split("\n\t\t"+name+" {")[1].split("\n\t\t};")[0]
        assert re.search('phandle = <([^>]+)>;', block)[1] == re.search('qcom,mccc = <([^>]+)>;', text)[1]
        reg = re.search('reg = <([^>]+)>;', block)[1].split()
        assert hashlib.sha256(" ".join(reg).encode()).hexdigest() == "83a09fbd8501aa393cc60941a3b23da81eb538749f4d7c012b0865898b4ce2c3"
        assert int(reg[1], 16) == 0x54
        found.add(int(reg[0], 16)+0x50)
    result, = found
    return result


def ladder_source(src):
    prev.reduced(src)
    mode = "model" if src.name == "model-src" else "board"
    original = paths(builder.ref.BASE, mode)[0]
    for path, pins in json.loads((HERE/"sources.json").read_bytes()).items():
        if path.startswith("init/") and path != "init/main.c":
            read(src/path, pins[mode])
        else:
            (src/path).write_bytes(read(original/path, pins[mode]))
    for name, target in (("ladder.h","include/linux/y2q-ladder.h"),
                         ("ladder.c","init/ladder.c"), ("llcc.inc","drivers/soc/qcom/llcc.inc")):
        shutil.copyfile(HERE/name, src/target)
    (src/"init/mccc.h").write_text(f"#define Y2Q_PERIOD {period_register():#x}ULL\n")
    makefile = src/"init/Makefile"
    if "obj-y += ladder.o" not in makefile.read_text():
        with makefile.open("a") as f:
            f.write("\nobj-y += ladder.o\n")
    run("patch", "--batch", "--fuzz=0", "--no-backup-if-mismatch", "-p1",
        cwd=src, input=(HERE/"ladder.patch").read_bytes())


builder.reduced = ladder_source
builder.prepare = prepare_init

if __name__=="__main__":
    assert __debug__ and D == D.resolve()
    os.umask(0o077)
    os.environ["TMPDIR"] = str(D/"tmp")
    step, = sys.argv[1:]
    if step == "setup":
        builder.ref.setup(D)
        for mode in PINS:
            src,obj = paths(D, mode)
            run(src/"scripts/config","--file",obj/".config","-e","INTERCONNECT_QCOM_OSM_L3","-e","QCOM_LLCC")
            run("bash",builder.BASE/"configure.sh",D,mode,"olddefconfig")
            read(obj/".config",PINS[mode][0])
    elif step == "build":
        builder.build(10)
    elif step in ("package","audit"):
        if step == "package":
            read(TOOLS/"memlat.c","21086bf53eaff70bb3240ba2f163061fe3393ab99e5eb0cad83138cb2b563a69")
            out = D/"candidate/ramfs/memlat"
            run("aarch64-linux-gnu-gcc", "-O3", "-static", "-s", "-Wall", "-Wextra", "-Werror",
                TOOLS/"memlat.c", "-o", out)
            run("file", out)
        getattr(builder,step)()
    else:
        raise ValueError(step)
