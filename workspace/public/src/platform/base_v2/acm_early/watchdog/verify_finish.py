"""Offline check of the four armed finish VM cases. No Download endpoint is inferred."""
import os
import re
import sys

from early_build import ARMED_FINISH, OUT, pin, publish, read, require, sha
from armed_finish import STUDY
from finish_vm import CASES
from verify_vm import one
import station_soak_vm as lab


def verify_case(case, src):
    mode = case.name
    observed, = case.glob("trial-*/observed.json")
    folder = observed.parent
    data = read(observed)
    info = read(src/"build-sk02.json")
    require(info["armed_finish"] and info["vm"] and info["credentials"]=="PUBLIC_VM"
            and info["archive"]==sha(src/"init.cpio.gz") and info["kernel"]==sha(src/"Image")
            and data["source"]==pin(src/"build-sk02.json") and data["console"]==pin(folder/"console.log")
            and data["trace"]==pin(folder/"trace.jsonl"), "different VM inputs")
    log = (folder/"console.log").read_text()
    psci = case/"psci.log"
    require(re.findall(r"PSCI Call x0=0x0*8400000([89]) ",psci.read_text())==
            (["8"] if mode=="normal" else ["9"]), "wrong terminal event")
    require("ok=0" not in log and "stage=15 " not in log and "SOAK observer " not in log
            and log.count("SOAK long ")==1 and data["rows"]==info["duration"]//30+1,
            "failed service, disarm or coordinator exit")
    one(log,rf"VM guardian ready ms=\d+ mode={mode}")
    pid = one(log,r"VM coordinator ms=\d+ fds=1 owner=(\d+)")
    one(log,rf"VM finish ms=\d+ fds=1 owner={pid}")
    ms,feed,kicks = map(int,one(log,r"VM finishing ms=(\d+) last=(\d+) kicks=(\d+)"))
    active = re.findall(r"^BASE_CHECK stage=12 step=(\d+) ok=1 errno=0 ms=(\d+) value=0 2147483649 \d{1,3} 0$",log,re.M)
    # Open emits the first ACTIVE sample. All later samples follow a ping.
    pings=len(active)-1
    require([int(step) for step,_ in active[-kicks:]]==list(range(kicks))
            and 0<=int(active[-1][1])-feed<1000 and 0<=ms-feed<15000, "wrong last feed")
    arm=one(log,r"VM armed ms=\d+ arm_us=(\d+) starts=1 pings=0 stops=0")
    checkpoints = {"normal": ("finish","end"), "blocked": ("finish","end","blocked"),
                   "frozen": ("finish","frozen"), "reset": ("finish",)}
    for event in checkpoints[mode]:
        one(log,rf"VM {event} ms=(\d+) arm_us={arm} starts=1 pings={pings} stops=0")
    if mode in ("normal","blocked"):
        one(log,rf"SOAK return active=1 armed=1 rows={data['rows']} ms=\d+")
        restart=int(one(log,r"VM intercepted RESTART2 download ms=(\d+)"))
        require(ms<=restart<feed+32000,"restart outside timer")
    else:
        require("RESTART2" not in log and "SOAK return" not in log, "unexpected restart")
        restart=None
    value=dict(lab.sta.config(src),variant="BV21",study=STUDY,duration=info["duration"])
    owner=read(folder/"owner.json")
    station=lab.sta.station.decode(folder,value,owner,virtual=True)
    require(station==data["station"] and station["send_accepted"],"station drift")
    result=dict(finish_ms=ms,last_feed_ms=feed,service_kicks=kicks,total_pings=pings,
                restart_ms=restart,observed=pin(observed),psci=pin(psci))
    if mode=="reset":
        require(not (folder/"shutdown.json").exists() and "G0Q_RAM_PARK error=0" not in log,
                "reset after finish record")
    else:
        note=lab.sta.station.verify_shutdown(value,folder,owner,station,virtual=True)
        require(note["armed"] and not note["disabled"] and "G0Q_RAM_PARK error=0" in log and
                (note["ms"],note["last_feed_ms"],note["kicks"])==(ms,feed,kicks), "finish mismatch")
        result["shutdown"]=note["shutdown"]
        if mode!="normal":
            # Host receipt to QEMU exit is an independent approximate interval.
            lag=(data["exited"]-read(folder/"shutdown.json")["at"])/1e6
            require(abs(lag+(ms-feed)-32000)<1500, "reset inconsistent with last ping")
            result["receipt_to_exit_ms"]=round(lag,3)
    return result


if __name__=="__main__":
    os.umask(0o077)
    require(ARMED_FINISH, "select the armed finish variant")
    short, faults, full, normal = (OUT/name for name in sys.argv[1:])
    results={}
    for mode in CASES:
        case,src = (normal/mode, full) if mode=="normal" else (faults/mode, short)
        results[mode]=row=verify_case(case,src)
        print(mode,row["finish_ms"],row["last_feed_ms"],row["restart_ms"],row["service_kicks"])
    publish(normal/"matrix.json",dict(cases=results,authority=False,device_actions=0))
