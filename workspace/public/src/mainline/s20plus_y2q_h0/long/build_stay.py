"""Offline SM-G986N long-stay build from the exact retained base2 sources."""
import argparse
import os
import re
import shutil
import struct
import subprocess as sp
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
Z = HERE.parent/"base2"
sys.path.insert(0, str(Z))
import build2 as prev
from build2 import b, paths, read, ref, sha, run, local_adapter
sys.path.insert(0, str(HERE))
BASE = prev.BASE
D = prev.D.with_name("s20plus-y2q-usb-ssh-longstay-20261223")
prev.D = b.D = D
PINS = {
    "board": ("94856a159339de6cb6a10148cf7dfb0c10e13ec5989cc02b92108346ab9e5caf", 6488064),
    "model": ("29ab8ba1d137c5d575ec6b1f005a0f016bbc17778a285463cbd47fc28bdc261c", 6881280),
}
for key, (pin, extent) in PINS.items():
    ref.PINS[key] = (ref.PINS[key][0], pin, extent)
b.PINS = PINS

def patch(path):
    run("patch", "--no-backup-if-mismatch", "--batch", "--fuzz=0", "-p1", cwd=path.parent,
        input=(HERE/(path.name+".patch")).read_bytes())


def setup():
    ref.setup(D)
    for mode in PINS:
        src, obj = paths(D, mode)
        run(src/"scripts/config", "--file", obj/".config", "-e", "INTERCONNECT_QCOM_OSM_L3")
        run("bash", BASE/"configure.sh", D, mode, "olddefconfig")
        read(obj/".config", PINS[mode][0])


def prepare(c):
    prev.customize(c)
    body = (c/"return.h").read_text()
    old = read(Z/"guardian.inc", "29a4e1c4aa96945e62a4952a94c5aafe81364953c3d28e79206fcd0534558314").decode()
    assert body.count(old) == 1
    (c/"guardian.inc").write_text(old)
    patch(c/"guardian.inc")
    (c/"return.h").write_text(body.replace(old, (c/"guardian.inc").read_text()))
    shutil.copyfile(HERE/"exit.inc", c/"exit.inc")
    path = c/"init.c"
    src = path.read_text()
    assert src.count("            mux_once();") == 1
    path.write_text(src.replace("            mux_once();", '''            mux_once();
            if ((sample.result == VERIFIED || sample.result == ALREADY_USB) &&
                write_attribute("/sys/kernel/y2q_power", "muxok"))
                return_note("POWER_UNAVAILABLE");'''))


def tables():
    """Extract MHz-to-device votes. Bound each row by all six trees and both DDR maps."""
    root = D.parents[1]/"s20-mux"
    tables = {}
    for i in range(6):
        s = (root/f"board-{i}.dts").read_text()
        for policy in (0, 4, 7):
            for device, name in enumerate(("llcc-ddr", "cpu-llcc", "cpu-l3")):
                if policy == 7 and device != 2:
                    continue
                source = s.split(f"qcom,cpu{policy}-{name}-latmon {{")[1].split("\n\t\t\t};")[0]
                rows = re.findall("qcom,core-dev-table = <(.*?)>;", source)
                assert len(rows) == (2 if device == 0 else 1)
                for row in rows:
                    values = [int(x, 16) for x in row.split()]
                    data = list(zip(values[::2], values[1::2], strict=True))
                    assert data == sorted(data) and data[0][0] == 300000
                    assert all(0 < v <= (10437, 15258, 1612800000)[device] for _,v in data)
                    key = f"rates_{min(policy, 4)}_{device}"
                    tables.setdefault(key, []).append(data)
    result = ["struct point { u32 cpu, rate; };"]
    for name, variants in sorted(tables.items()):
        common = set.intersection(*[{v for _,v in tab} for tab in variants])
        data = []
        for cpu in sorted({x for tab in variants for x,_ in tab}):
            # Match Samsung core_to_dev_freq, then choose a shared lower row.
            ceiling = min(next((v for x,v in tab if x >= cpu), tab[-1][1]) for tab in variants)
            val = max(v for v in common if v <= ceiling)
            if data and val == data[-1][1]:
                data.pop()
            data.append((cpu, val))
        assert data and all(data[i][1] < data[i+1][1] for i in range(len(data)-1))
        rows = ", ".join(f"{{{f},{v}}}" for f,v in data)
        result.append(f"static const struct point {name}[] = {{ {rows}, {{0,0}} }};")
    for i, name in ((0,"little"), (4,"big")):
        result.append(f"static const struct point *const {name}[] = {{ rates_{i}_0, rates_{i}_1, rates_{i}_2 }};")
    return "\n".join(result)+"\n"


def build(minutes):
    read(Z/"build2.py", "516e419c280bbfcea2af2ada1ae522832a28da24c409787adac9a54e7f682e42")
    mod = local_adapter(b.SSH/"build_ssh.py", "6f80e71548b9d3a4d6dd2a5550378fa02d5138337467cb30e3cefaa1b0f6b08b",
                       [("    mod.prepare(c,", "    prepare(c)\n    mod.prepare(c,")], dict(prepare=prepare))
    mod.init(D)
    board = D/"candidate/board.dtb"
    def prop(node, field):
        return sp.check_output(["fdtget", "-ts", board, node, field], text=True).strip()
    se, pm = prop("/aliases", "i2c0"), prop("/__symbols__", "pm8150_0")
    assert se.endswith("/i2c@980000") and pm.endswith("@0")
    assert not any(n.endswith("@4") for n in sp.check_output(
        ["fdtget","-l",board,pm.rsplit("/",1)[0]], text=True).split())
    rates = tables()
    for mode, (pin, extent) in PINS.items():
        src, obj = paths(D, mode)
        target = src/"init"
        read(obj/".config", pin)
        (target/"base.c").write_bytes(read(Z/"base.c", "9659da3d0d68be6629839ed1a0993cee3a5d77336c77a204ca531c96c20be5ab"))
        patch(target/"base.c")
        for name in ("epss.h", "heap.h"):
            shutil.copyfile(BASE/name, target/name)
        run("patch","--batch","--fuzz=0","-p1",cwd=target,input=(Z/"epss.patch").read_bytes())
        patch(target/"epss.h")
        for path in HERE.glob("*.h"):
            shutil.copyfile(path, target/path.name)
        (target/"bindings.h").write_text(f'#define SE0_PATH "{se}"\n#define PM_PATH "{pm}"\n'
                                         f'#define STAY_MINUTES {60 if mode=="model" else minutes}\n')
        (target/"rates.h").write_text(rates)
        osm = src/"drivers/interconnect/qcom/osm-l3.c"
        osm.write_bytes(read(paths(ref.BASE,mode)[0]/osm.relative_to(src),
                             "1e6ee1a0ad4717797d8fcaf3948a314a99c7c73fbc7f1e24cc8535b4ad325135"))
        patch(osm)
        makefile = target/"Makefile"
        if "obj-y += base.o" not in makefile.read_text():
            with makefile.open("a") as f:
                f.write("\nobj-y += base.o\n")
        run("bash", BASE/"configure.sh", D, mode, "Image")
        read(obj/".config", pin)
        image = obj/"arch/arm64/boot/Image"
        run("file", image, obj/"init/base.o", obj/"drivers/interconnect/qcom/osm-l3.o")
        print(mode, image.stat().st_size, struct.unpack_from("<3Q", image.read_bytes(), 8), flush=True)


def package():
    c = D/"candidate"
    src = read(BASE/"bench.c","b8ef28ade9ea802da0e5c2a2d04072b4068b75a09753086444f9a0c63e921d47").decode()
    (c/"bench.c").write_text(src.replace("int main(void)", (HERE/"memory.inc").read_text()+
        "\nint main(void)").replace("if (cpus())", "if (cpus() || streams())"))
    bb = D.parent/"s20plus-y2q-fdt-d0-20261123/busybox"
    applets = sp.check_output(["timeout","-k","2","5","qemu-aarch64",bb,"--list"], text=True).split()
    assert {"sort","awk","sed","head","tail"}.issubset(applets)
    helper = local_adapter(BASE/"build_base.py",
        "3dcc548c374224ff18e8c8d954336d442385491845060ae621162096505f27cc", [
        ('HERE/"bench.c"', 'c/"bench.c"'),
        ('for name in ("ps",', '''f.write(f"file /bin/heartbeat {longdir}/heartbeat 0755 0 0\\n")
            for name in ("sort", "sed", "tail", "awk", "ps",''')], dict(longdir=HERE))
    helper.D, helper.PINS = D, PINS
    for k,v in PINS.items():
        ref.PINS[k] = (ref.PINS[k][0], *v)
    helper.package()


def audit():
    helper = local_adapter(BASE/"build_base.py",
        "3dcc548c374224ff18e8c8d954336d442385491845060ae621162096505f27cc", [
        ("len(entries) == 46","len(entries) == 51"),
        ('"init", "bin/bench",', '"init", "bin/heartbeat", "bin/bench",')], {})
    helper.D, helper.PINS = D, PINS
    for k,v in PINS.items():
        ref.PINS[k] = (ref.PINS[k][0], *v)
    helper.audit()


if __name__=="__main__":
    os.umask(0o077)
    assert __debug__ and D.resolve() == D
    os.environ["TMPDIR"] = str(D/"tmp")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=("setup","build","package","audit"))
    p.add_argument("--minutes", type=int, choices=(10,60), default=10)
    args = p.parse_args()
    if args.step == "build":
        build(args.minutes)
    else:
        globals()[args.step]()
