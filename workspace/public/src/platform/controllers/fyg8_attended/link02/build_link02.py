"""H0 rebuild of LINK_01 and the failure-only LINK_02 RAM candidate."""
import difflib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"bridge"))
import build_bridge as bridge
from build_bridge import OUT, SRC, only, part, require, sha, service

LINK = OUT/"s22plus-v2-link-qualification-20261216/01/build/board"
GUARD = bridge.station.GUARD
GO = OUT/"s22plus-usb-backup-image-h0-20261204-1/toolchain/usr/lib/go-1.26"
RAM = "20e5be2fe75fd13bb322506710c8cdf35f4ff113d1d9702737ff2fc9fdde127a"
SOURCES = ("board.inc", "owner.c", "phase_peer.h", "peer_constants.h", "pc_power_calibration.h",
           "debian/service.c", "debian/peer_constants.h", "debian/phase_peer.h", "transport.go", "roles.go")
RENEW = set(service.MEMBERS) | {f"identity/{role}-{name}" for role in ("observe", "cancel")
                                for name in ("client.crt", "server.crt", "server.key")}
CC = ["aarch64-linux-gnu-gcc", "-std=gnu11", "-O2", "-static", "-s", "-ffunction-sections",
      "-fdata-sections", "-Wl,--gc-sections", "-Wall", "-Werror", "-Wno-unused-function",
      "-Wno-misleading-indentation", "-I", service.base.ROOT/"resident", "-I", SRC/"native-init"]


def render(source):
    """Insert the diagnostic as one block, preserving the normal board_station verbatim."""
    station = part(source, "static void board_station(void){", "int address_matches(")
    station = only(station, "board_station", "diag_station")
    station = only(station, '"/run/net/fw"', '"/network/fw"')
    require(station.count("mark(") == 2, "module marks")
    station = station.replace("mark(", "diag_mark(")
    diag = only((HERE/"failure.inc").read_text(), "/* STATION */", station.rstrip())
    s = only(source, "while(now_ms()<120000)", "while(now_ms()<90000)")
    s = only(s, "    deadline=120000;", "    deadline=90000;")
    start = "static int w12_session(void)"
    s = only(s, start, diag+"\n"+start)
    s = only(s, "    if(usb())return 11;", """    int usb_errno=usb();
    if(usb_errno)return link02_failure(11,usb_errno);""")
    return only(s, "    if(c<0 || socketpair(", """    if(c==-1)return link02_failure(12,0);
    if(c<0 || socketpair(""")


def rebuild(root):
    """Regenerate all sources and rebuild both original ELFs before making any edit."""
    prior = root/"board"
    os.environ.update(GOROOT=str(GO), GOCACHE=str(root/"gocache"), GOENV="off",
                      PATH=str(GO/"bin")+os.pathsep+os.environ["PATH"])
    bridge.build(prior, False)
    require(sha(LINK/"init.cpio.gz") == RAM, "LINK_01 RAM changed")
    ram = service.unpack((LINK/"init.cpio.gz").read_bytes())
    require(all((prior/n).read_bytes() == (LINK/n).read_bytes() for n in SOURCES)
            and all((prior/n).read_bytes() == ram[n][0] for n in ("init", "transport")),
            "LINK_01 source or executable mismatch")
    fresh = service.unpack((prior/"init.cpio.gz").read_bytes())
    require(len(RENEW) == 11 and set(fresh) == set(ram)
            and {k for k in ram if ram[k] != fresh[k]} == RENEW
            and all(ram[k][1:] == fresh[k][1:] for k in RENEW), "unapproved member drift")
    require(service.codec().archive({**fresh, **{k: ram[k] for k in RENEW}})
            == (LINK/"init.cpio.gz").read_bytes(), "LINK_01 reconstruction")
    return prior, fresh


def build(root):
    prior, fresh = rebuild(root)
    board = root/"link02"
    (board/"debian").mkdir(parents=True)
    for n in SOURCES + ("transport",):
        shutil.copyfile(prior/n, board/n)
    source = (prior/"owner.c").read_text()
    updated = render(source)
    (board/"owner.c").write_text(updated)
    diff = difflib.unified_diff(source.splitlines(True), updated.splitlines(True),
                                "LINK_01/owner.c", "LINK_02/owner.c")
    (root/"owner.diff").write_text("".join(diff))
    for name in ("init", "init-repeat"):
        subprocess.run([*CC, board/"debian/service.c", board/"owner.c", GUARD, "-o", board/name],
                       check=True, timeout=60)
        require(b"ARM aarch64" in subprocess.check_output(["file", board/name]), "wrong ISA")
    require(sha(board/"init") == sha(board/"init-repeat"), "nonreproducible init")
    fresh["init"] = ((board/"init").read_bytes(), *fresh["init"][1:])
    (board/"init.cpio.gz").write_bytes(service.codec().archive(fresh))
    info = dict(authority=False, device_actions=0, sealed=False,
                link01=RAM, credentials="../board/keys", renewed=sorted(RENEW),
                inputs={n: sha(HERE/n) for n in ("build_link02.py", "failure.inc")},
                components={n: sha(board/n) for n in SOURCES+("init", "transport", "init.cpio.gz")},
                diff=sha(root/"owner.diff"), guard=sha(GUARD))
    (board/"build.json").write_text(json.dumps(info, indent=2)+"\n")
    return board


def create():
    require(__debug__ and sys.flags.isolated, "python3 -I -B required")
    os.umask(0o077)
    root = Path(tempfile.mkdtemp(prefix="s22plus-v2-link02-h0-", dir=OUT))
    print(root.name, flush=True)
    return build(root)


if __name__ == "__main__":
    create()
