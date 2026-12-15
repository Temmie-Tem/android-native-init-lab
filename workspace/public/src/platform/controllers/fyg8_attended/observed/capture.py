"""H0 local adapter identity. Freeze before qualification. No handset traffic."""
import json
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qualify_observed import PREVIOUS, OUT, CLOSED, require, pin, read, verify
from s22plus_native_records_v3 import publish
from s22plus_v2_attended_registry import address, observe
import s22plus_mainline_access_v1 as access


def capture(q):
    require(q.resolve()==q and q.is_relative_to(OUT) and pin(PREVIOUS/"closed.json")["sha256"]==CLOSED,
            "wrong previous run")
    d=PREVIOUS/"operation-0001/io-mainline-evidence"
    c=read(PREVIOUS/"closed.json")
    task=read(verify(c["task"]))
    old=read(verify(task["N"]["qualification"]))["lan_plan"]
    snapshot=d/"network-W/addresses-before.capture.json"
    require(pin(snapshot) in [r["receipt"] for r in read(verify(c["raw_captures"]))["captures"]],"missing adapter capture")
    handle=access.raw.load_handle(snapshot)
    access.require_host(handle)
    _,mac=address(json.loads(access.raw.read_stdout(handle,maximum=262144)),old)
    end=read(verify(c["current_android_terminal"]))
    req=read(verify(end["mainline"]["observation"]["proof"]["lan_observations"]["lan-intent.json"]))
    require(all(old[k]==req[k] for k in ("interface","ifindex")), "wrong interface")
    folder=q/"build/board"
    link=observe(task["mainline_access"],folder,old,req["peer"][0],mac,remeasure=True)
    publish(folder/"lan_plan.json",link)
    print("Same adapter, host prefix and direct route",old["ifindex"],link["plan"]["ifindex"])


if __name__=="__main__":
    os.umask(0o077)
    capture(Path(sys.argv[1]).absolute())
