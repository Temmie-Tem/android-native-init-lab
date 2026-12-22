"""Inert base v2 H0 build. No provision, seal, registration or live entry."""
import argparse
import os
from pathlib import Path
import shutil

from acm_early import build_early as early
from build_l1 import HERE, read, require, sha, sk


def build(folder, mode="off", stop=80, resume=75):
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
        edit(folder, "battery.inc", ("unsigned end_ms,", "unsigned raw_soc, end_ms,"),
             (".end_ms=end,", ".raw_soc=soc, .end_ms=end,"))
        edit(folder, "board_live.inc",
             ("static int sk02(void)", '#include "charge_stop.inc"\nstatic int sk02(void)'),
             ("            life->ring[(row.seq-1)%SLOTS]=row;", """            if (!charge_row(&m,&row,r->raw_soc)) {
                acm_note("charge-stop-failed",row.seq);
                break;
            }
            life->ring[(row.seq-1)%SLOTS]=row;"""))
        flags = [f"-DCHARGE_TRIAL={int(mode=='trial')}", f"-DCHARGE_STOP={stop}",
                 f"-DCHARGE_RESUME={resume}"]
    early.compile_init(folder, 1800, flags)
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    require(ram["init"][0] == (src/"init").read_bytes(), "donor init")
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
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
    args = parser.parse_args()
    build(sk.OUT/args.directory, args.charge, args.stop, args.resume)
