"""H0 only. Re-key the closed, no-omission pilot without changing executable members."""
from pathlib import Path
import hashlib
import gzip
import json
import os
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
SRC = ROOT/"workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"mainline/s22plus_wdt_h0/session")]
import build
from s22plus_native_records_v3 import pin, read, verify, require

OUT = ROOT/"workspace/private/outputs"
PILOT = OUT/"s22plus-soak-12h-h0-20261214/pilot/build"
PREVIOUS = OUT/"s22plus-v2-loss-attended-h0-20261216-1/task-1"
CLOSED = "87fb32a4e3790975a3ca0bcdfceac8a223ff9ea7313545732d8410b3d970e624"
PILOT_INIT = "96d4e5f54400525afe2a8a7dbadd196d241633e5ad0eb8980e6c003a06560edf"
MEMBERS = {"identity/"+name:name for name in ("client.crt","server.crt","server.key","binding")}
MEMBERS["wifi.key"] = "wifi.key"
PILOT_RAM = "996a187ea76c49f601b1ed75843fdc6013d0dc22dd49c3ad3d225075922fbba2"
VM_RAM = "193eb36395589111eaaed89ed5c37ced8f673a18379f34f8eab327f51ffab1e7"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def codec():
    model=build.R4/"cpio_model.py"
    require(sha(model)=="f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a","archive codec")
    sys.path.insert(0,str(model.parent))
    import cpio_model
    require(Path(cpio_model.__file__).resolve()==model.resolve(),"wrong cpio model")
    return cpio_model


def unpack(blob):
    # The retained helper only parses uid=0. Installed service members also
    # have non-root owners. Require exact re-encoding of every newc field.
    raw=gzip.decompress(blob)
    rows={}
    start=0
    while raw[start:start+6]==b"070701":
        fields=[int(raw[start+6+8*i:start+14+8*i],16) for i in range(13)]
        a=start+110
        name=raw[a:a+fields[11]-1].decode()
        if name=="TRAILER!!!":
            require(codec().archive(rows)==blob,"noncanonical archive")
            return rows
        a=(a+fields[11]+3)&~3
        require(name not in rows and fields[2]==fields[3],"bad archive ownership")
        rows[name]=(raw[a:a+fields[6]],fields[1],fields[2],fields[9],fields[10])
        start=(a+fields[6]+3)&~3
    raise ValueError("missing newc trailer")


def fresh(folder):
    require(__debug__ and folder.is_relative_to(OUT) and folder.resolve()==folder and
            pin(PREVIOUS/"closed.json")["sha256"]==CLOSED, "private preparation after healthy closure only")
    source=PILOT/"board"
    original=build.checked(source/"init.cpio.gz",PILOT_RAM)
    cfg=json.loads(build.checked(source/"build.json","10d605cc331867ea9741fcc9e0f6ee51999d7b7f8a7b533248ff2a46e97e14d1"))
    require(cfg["initramfs"]==PILOT_RAM and not cfg["vm"] and cfg["components"]["init"]==PILOT_INIT,
            "unexpected baseline")
    cp=codec()
    rows=unpack(original)
    require(len(rows)==80 and cp.archive(rows)==original, "noncanonical pilot")
    folder.mkdir(mode=0o700)
    build.credentials(folder/"keys")
    for name,file in MEMBERS.items():
        data=(folder/"keys"/file).read_bytes()
        require(data!=rows[name][0], "reused binding")
        rows[name]=(data,*rows[name][1:])
    for key in ("init","transport","pc-power/pc_service_power.ko"):
        require(build.sha(rows[key][0])==cfg["components"][key],"pilot runtime mismatch")
        (folder/Path(key).name).write_bytes(rows[key][0])
    ram=cp.archive(rows)
    require(unpack(ram)==rows, "ramdisk round trip")
    (folder/"init.cpio.gz").write_bytes(ram)
    cfg["initramfs"]=build.sha(ram)
    (folder/"build.json").write_text(json.dumps(cfg,indent=2)+"\n")
    print("pilot unchanged except five credentials", cfg["initramfs"])


if __name__=="__main__":
    os.umask(0o077)
    fresh(Path(sys.argv[1]).absolute())
