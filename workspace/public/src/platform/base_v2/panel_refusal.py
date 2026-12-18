"""Exercise a modeled r4 packet error in the diskless station VM."""
import json
import os
import shutil
import sys

import build_l0 as lab
from build_l0 import HOME, R4, sk, read, publish, sha, require


def verify_stop(console):
    require(console.count(b"SESSION_PANEL bytes=")==1 and
            console.count(b"SOAK return active=0 armed=1 rows=0 ")==1 and
            all(marker not in console for marker in
                (b"BASE_V2 panel DONE", b"SOAK long ", b"disarm=")), "panel refusal path")


def run(src, folder):
    info = read(src/"build-sk02.json")
    require(info["vm"] is True and info.get("credentials")=="PUBLIC_VM" and
            info.get("wire")=="BV21" and info["archive"]==sha(src/"init.cpio.gz"),"wrong fixture")
    ram = sk.unpack((src/"init.cpio.gz").read_bytes())
    require("model-panel-result" in ram and lab.build.PANEL_MODULE not in ram, "VM only")
    cases = json.loads(lab.build.checked(R4/"kernel-result.json",
        "27531551aa38307511f5f474ba88773f1389826eb2dfe145ce7dfc63a7305ee5"))
    raw = cases["raw_lines"]["error-packet2"].encode()
    require(lab.panel_off.decode(raw,1)["outcome"].startswith("ABORT"), "negative fixture")
    ram["model-panel-result"] = (raw,*ram["model-panel-result"][1:])
    folder.mkdir(mode=0o700)
    guest = folder/"vm"
    guest.mkdir()
    for name in ("board.inc","peer_constants.h"):
        shutil.copyfile(src/name,guest/name)
    (guest/"keys").mkdir(mode=0o700)
    for name in ("client.crt", "server.crt", "client.key", "binding", "wifi.key"):
        shutil.copyfile(src/"keys"/name,guest/"keys"/name)
    (guest/"init.cpio.gz").write_bytes(sk.archive(ram))
    info["files"]["model-panel-result"] = lab.build.sha(raw)
    info.update(archive=sha(guest/"init.cpio.gz"), negative="error-packet2")
    publish(guest/"build-sk02.json",info)
    try:
        lab.qualify(guest)
    except ValueError:
        # Positive harness expects the permit response. Check the independent
        # terminal observation, never classify a timeout as a successful stop.
        console, = folder.glob("trial-*/console.log")
        verify_stop(console.read_bytes())
        publish(folder/"refusal.json",dict(source=lab.pin(src/"build-sk02.json"),
                fixture=lab.pin(guest/"build-sk02.json"), console=lab.pin(console),
                vm=True, authority=False, device_actions=0, result="UNPROMOTED_ARMED_RETURN"))
        return
    raise ValueError("packet error admitted")


if __name__=="__main__":
    os.umask(0o077)
    lab.configure()
    require(len(sys.argv)==3, "VM_DIRECTORY NEW_DIRECTORY")
    src,dest = [HOME/n for n in sys.argv[1:]]
    require(all(p.parent==HOME and p.resolve()==p for p in (src,dest)), "private directories")
    run(src/"vm",dest)
