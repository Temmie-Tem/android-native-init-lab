"""Base v2 H0 build. Inert by default. No seal, registration or live entry."""
import argparse
import os
from pathlib import Path
import shutil

from acm_early import build_early as early
import battery
from build_l1 import HERE, only, read, require, sha, sk


def charge_meter(folder):
    """Specialize just the retained BV21 meter. Use local ACM build inputs."""
    from mainline.s22plus_soak_h0 import completion
    completion.KERNEL = sk.OUT/"acm"
    dest = folder/"meter"
    dest.mkdir()
    for name, digest in battery.METER.items():
        raw = sk.build.checked(sk.OUT/"charge-meter"/name, digest)
        (dest/name).write_bytes(raw)
    shutil.copyfile(HERE/"charge_bus.inc", dest/"charge_bus.inc")
    header = dest/"telemetry_core.h"
    header.write_text(only(header.read_text(), "(revision & 7) == 2", "revision == 2"))
    source = dest/"pc_service_power.c"
    code = battery.module_source(source.read_text(), only)
    for before, after in [
        ("No gauge/charger setter or bus scan.", "Opt-in charge bit only."),
        ("SAMPLE_COUNT 11\n#define LAST_SAMPLE_MS 410000",
         "SAMPLE_COUNT 61\n#define LAST_SAMPLE_MS 1950000"),
        ("static int read_gauge(", "static int charge_snapshot(struct i2c_client *,u64);\nstatic int read_gauge("),
        ("if (*detail<0) rc=*detail;", "if (*detail<0) rc=*detail;\n            else rc=charge_snapshot(charger,deadline);"),
        ("static int overlay_id;", 'static int overlay_id;\n#include "charge_bus.inc"'),
        ("atomic64_set(&completed_ms, end);", "charge_detail=detail; charge_soc=gauge.soc_raw; charge_stamp=end;\n    atomic64_set(&completed_ms, end);"),
        ('"P2 %u %llu %llu %d %u %u %u %u', '"P3 %u %llu %llu %d %u %u %u %u %u %u %u %u'),
        ("gauge.current_raw,detail);", "gauge.current_raw,detail,control.ok,control.input,control.prot,control.mode);"),
    ]:
        code = only(code, before, after)
    source.write_text(code)
    return completion.module(dest, early.acm.KERNEL).read_bytes()


def build(folder, mode="off", stop=80, resume=75, *, station=False):
    require(not station or mode == "trial", "station is trial-only")
    require(mode in ("off", "soc", "trial") and 0 <= resume < stop <= 100, "charge options")
    src = early.BASE
    require(sha(src/"result.json") == early.BASE_SHA, "inert ACM donor")
    data = read(src/"result.json")
    early.acm.kernel()
    require(data["credentials"] == "INERT_BOARD" and
            sha(src/"init.cpio.gz") == data["archive"], "wrong archive")
    require(folder.resolve() == folder and folder.parent == sk.OUT, "local output")
    folder.mkdir(mode=0o700)
    for item in data["generated"]:
        name = Path(item["path"]).name
        shutil.copyfile(src/name, folder/name)
        require(sha(folder/name) == item["sha256"], "source drift " + name)
    early.render(folder, False, 1)
    flags = []
    if mode != "off":
        from provision import edit
        shutil.copyfile(HERE/"charge_stop.inc", folder/"charge_stop.inc")
        # Keep the uncapped 8.8 SOC for policy only. BV21 stays byte compatible.
        edit(folder, "battery.inc", ("unsigned end_ms,", "unsigned raw_soc, ok, input, prot, mode, end_ms,"),
             ("unsigned ordinal,", "unsigned ok, input, prot, mode, ordinal,"),
             ('"P2 %u %llu %llu %d %u %u %u %u%c"', '"P3 %u %llu %llu %d %u %u %u %u %u %u %u %u%c"'),
             ("&detail,&extra)!=8", "&detail,&ok,&input,&prot,&mode,&extra)!=12"),
             ("detail>255", "detail>255 || ok>255 || input>255 || prot>255 || mode>255"),
             (".end_ms=end,", ".raw_soc=soc, .ok=ok, .input=input, .prot=prot, .mode=mode, .end_ms=end,"))
        edit(folder, "board_live.inc",
             ("static int sk02(void)", '#include "charge_stop.inc"\nstatic int sk02(void)'),
             ("            life->ring[(row.seq-1)%SLOTS]=row;", """            if (!charge_row(&m,&row,r)) break;
            life->ring[(row.seq-1)%SLOTS]=row;"""))
        flags = [f"-DCHARGE_TRIAL={int(mode=='trial')}", f"-DCHARGE_STOP={stop}",
                 f"-DCHARGE_RESUME={resume}"]
    early.compile_init(folder, 1800, flags)
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    require(ram["init"][0] == (src/"init").read_bytes(), "donor init")
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
    if mode != "off":
        key = "pc-power/pc_service_power.ko"
        ram[key] = (charge_meter(folder), *ram[key][1:])
    if station:
        from external import provision
        provision(ram, folder)
    raw = sk.archive(ram)
    require(sk.unpack(raw) == ram, "archive round trip")
    early.acm.layout.Layout(early.acm.layout.decode(raw)).audit()
    (folder/"init.cpio.gz").write_bytes(raw)
    print(mode, folder, sha(folder/"init.cpio.gz"))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    parser.add_argument("--charge", choices=("off","soc","trial"), default="off")
    parser.add_argument("--stop", type=int, default=80)
    parser.add_argument("--resume", type=int, default=75)
    parser.add_argument("--station", action="store_true",
                        help="use retained private BV21 identities for the trial")
    args = parser.parse_args()
    build(sk.OUT/args.directory, args.charge, args.stop, args.resume, station=args.station)
