"""Replay all six guest consoles, model counters and independent PSCI traces."""
import os
import re
import sys

from early_build import OUT, pin, publish, read, require, sha
from exercise import CASES


def one(text, pattern):
    rows = re.findall("^"+pattern+"$", text, re.M)
    require(len(rows)==1, "expected one "+pattern)
    return rows[0]


def assess(mode, log, psci):
    guardian = int(one(log,rf"VM guardian ready ms=(\d+) mode={mode}"))
    reset = mode=="between"
    terminal = re.findall(r"PSCI Call x0=0x0*8400000([89]) ",psci)
    require(terminal==(["9"] if reset else ["8"]), "unexpected reset/poweroff")
    require("ok=0" not in log and "malformed end" not in log, "guest failure")
    row = dict(guardian_ms=guardian, reset=reset)
    if reset:
        require("RESTART2" not in log and "SOAK return" not in log, "software return on bite")
    else:
        row["download_ms"]=int(one(log,r"VM intercepted RESTART2 download ms=(\d+)"))
        one(log,r"SOAK return active="+("1 armed=0 rows=11" if mode=="normal" else "0 armed=0 rows=0")+r" ms=\d+")
    if mode=="before":
        require("BASE_CHECK" not in log and "VM armed" not in log and
                row["download_ms"]>=165000, "unexpected coverage before arm")
        return row
    _, arm = map(int,one(log,r"VM armed ms=(\d+) arm_us=(\d+) starts=1 pings=0 stops=0"))
    row["arm_us"]=arm
    stages = re.findall(r"^BASE_CHECK stage=(\d+) ",log,re.M)
    active = [int(t) for t in re.findall(
        r"^BASE_CHECK stage=12 step=\d+ ok=1 errno=0 ms=(\d+) value=0 2147483649 \d{1,3} 0$",log,re.M)]
    require(active and stages==["3","4","7"]+["12"]*len(active)+(["15"] if mode=="normal" else [])
            and "WREG2 REGISTERED uids=ff states=ff" in log, "wrong watchdog lifecycle")
    require(guardian*1000<=arm<(active[0]+1)*1000 and active[0]-arm//1000<1000 and
            all(0<=b-a<15000 for a,b in zip(active,active[1:])), "stale or reversed time")
    row.update(active_ms=active[0], pings=len(active)-1)
    if not reset:
        _, last_arm, pings, stops = map(int,one(log,r"VM end ms=(\d+) arm_us=(\d+) starts=1 pings=(\d+) stops=(\d+)"))
        require(last_arm==arm and pings==row["pings"] and stops==int(mode=="normal"),
                "unexpected rearm, hidden ping or disarm")
    expected = [] if mode in ("stop","between") else [("queued","0","0"),("parent","1","1")]
    if mode in ("miss","normal"):
        expected.append(("released","0","0"))
        row["release_ms"]=int(one(log,r"VM released ms=(\d+) fds=0 owner=0"))
        last = max(t for t in active if t<=row["release_ms"])
        require(60000<=row["release_ms"]<105000 and row["release_ms"]-last<15000, "late handover")
    if mode=="normal":
        owner = one(log,r"VM coordinator ms=\d+ fds=1 owner=(\d+)")
        require(int(owner)>1, "wrong coordinator")
        expected.append(("coordinator","1",owner))
        taken, started, count = map(int,one(log,r"VM taken ms=(\d+) arm_us=(\d+) starts=1 pings=(\d+) stops=0"))
        kicks = int(one(log,r"SOAK stopped reason=0 disarm=0 kicks=(\d+)"))
        require(0<=taken-row["release_ms"]<1200 and started==arm and
                "BASE_V2 panel DONE 4/4" in log and log.count("SOAK long ")==1 and
                count-1+kicks==pings and active[count]<=taken, "failed transfer or kick accounting")
        row.update(taken_ms=taken, service_kicks=kicks)
    else:
        require(all(x not in log for x in ("SOAK long ","VM taken ","panel DONE")), "unexpected promotion")
        if mode=="miss":
            require(active[-1]<=row["release_ms"] and row["download_ms"]-row["release_ms"]>=1200,
                    "feeding after release or missing takeover deadline")
        else:
            require(len(active)==1, "autonomous early ping")
    require(re.findall(r"^VM (\w+) ms=\d+ fds=(\d+) owner=(\d+)$",log,re.M)==expected, "watchdog ownership")
    return row


def replay(src, folder):
    manifest = src/"build-sk02.json"
    info = read(manifest)
    require(info["vm"] and sha(src/"init.cpio.gz")==info["archive"], "wrong fixture")
    results={}
    for mode in CASES:
        case = folder/mode
        log, = case.rglob("console.log")
        trace = case/"psci.log"
        row = assess(mode, log.read_text(), trace.read_text())
        print(mode, row)
        if mode=="normal":
            verified=read(log.parent/"verified.json")
            report=verified["report"]
            require(verified["console"]==pin(log) and verified["source"]==pin(manifest)
                    and verified["trace"]==pin(log.parent/"trace.jsonl")
                    and report["end"]==300 and report["samples"]==11 and report["reset"] is False
                    and verified["shutdown"]["disabled"] is True
                    and verified["shutdown"]["kicks"]==row["service_kicks"], "incomplete BV21 run")
        results[mode]=dict(row,console=pin(log),psci=pin(trace))
    publish(folder/"matrix.json",dict(source=pin(manifest), cases=results, authority=False, device_actions=0))


if __name__=="__main__":
    os.umask(0o077)
    replay(*(OUT/name for name in sys.argv[1:]))
