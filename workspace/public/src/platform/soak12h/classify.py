"""Reparse private H0 receipts. A rejected trace has no observation verdict."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from probe import Ring, MAX_REPLY, Invalid, check, decode, observe_slot, WLAN_RECHECK, USB_RECHECK

ROOT = HERE.parents[3] / "private/outputs/s22plus-v2-soak12h-h0-20261217"
HORIZON = 43200


def verdict(ring, http, ssh, usb, wlan, due, duration, *, usb_lost=False, server5=False):
    """Use independent path outcomes. Never infer a reset from timeouts."""
    if ring.reset:
        return "RESET_OBSERVED", []
    last = ring.rows[-1] if ring.rows else None
    if last and last["stop"] == 1:
        check(last["battery"] >= 45000 or last["cpu"] >= 70000, "unconfirmed thermal stop")
        return "THERMAL_STOP", []
    if usb_lost and (http or ssh or wlan):
        return "USB_LOSS_WIFI_ALIVE", []
    if not (http or ssh) and not (server5 and usb):
        if not usb:
            check(not (http or ssh or wlan), "partial loss without USB evidence")
            return "BOTH_LOST", []
        check(last is not None, "no diagnostic sample")
        recent = [r for r in ring.rows if r["elapsed"] >= (due-60)*1000]
        prev = ring.rows[-len(recent)-1] if len(recent) < len(ring.rows) else {}
        hints = []
        if not last["lease"] or last["dhcp_fail"] > prev.get("dhcp_fail", 0):
            hints.append("DHCP")
        if last["rekey_fail"] > prev.get("rekey_fail", 0) or last["gtk"] > prev.get("gtk", 0):
            hints.append("rekey")
        if not last["link"] or last["disconnect"] > prev.get("disconnect", 0):
            hints.append("link")
        if last["brcm"] > prev.get("brcm", 0):
            hints.append("firmware")
        return "WIFI_LOSS_USB_ALIVE", hints
    check(due == duration and duration % 300 == 0, "short observation")
    check(len(ring.rows) == duration//30+1 and ring.rows[-1]["elapsed"] >= duration*1000,
          "incomplete sample coverage")
    for row in ring.rows:
        radio_ok = (row["link"] and row["lease"] > 0 and not row["disconnect"] and
                    not row["rekey_fail"] and not row["dhcp_fail"])
        check(not row["stop"] and row["kick_ok"] and not row["overruns"] and
              0 <= row["battery"] < 45000 and
              (row["cpu"] < 65000 and row["soc"] > 35 if server5 else row["cpu"] < 70000 and radio_ok),
              "negative or incomplete guest evidence")
    return ("HEALTHY_12H" if duration == HORIZON else None), []


def validate_rows(rows):
    prev = None
    counters = ("renew", "dhcp_fail", "supplicant", "disconnect", "gtk",
                "rekey_fail", "brcm", "errors", "overruns", "kicks")
    for r in rows:
        pids = r["rss"][:r["processes"]]
        check(len(set(pid for pid, _ in pids)) == len(pids) and all(pid and kib for pid, kib in pids)
              and not any(a or b for a, b in r["rss"][len(pids):]), "process inventory")
        check(0 <= r["soc"] <= 100 and r["charging"] in (0, 1, 2) and r["skin"] >= -1 and
              (not r["link"] or (-127 <= r["rssi"] <= 0 and r["bitrate"] > 0)) and
              0 <= r["lease"] <= 604800 and abs(r["uptime"]*1000-r["boot"]) <= 1100,
              "metric range")
        check((r["battery"] >= 45000 or r["cpu"] >= 70000) == (r["stop"] == 1),
              "thermal evidence mismatch")
        if prev:
            check(all(r[k] >= prev[k] for k in counters), "counter decreased")
            check(not prev["stop"], "sample after stop")
            check(not r["kick_ok"] or r["kicks"] > prev["kicks"], "stalled watchdog")
            if r["renew"] == prev["renew"]:
                check(abs(r["lease"]-max(0, prev["lease"]-30)) <= 2, "lease clock")
        prev = r


class Replay:
    """The live prober verified MACs with its ephemeral key. Offline integrity
    relies on the retained host receipt digest and trusted local storage."""
    protocol = None
    server5 = False

    def __init__(self, events, scale, *, permit_seconds=2, key=None):
        self.key = key
        self.permit_seconds = permit_seconds
        self.events, self.pos = events, 0
        self.ring = Ring(scale)
        self.counts = dict.fromkeys("AHSUW", 0)
        self.used = set()
        self.usb_rx = 0
        self.usb_windows = []
        self.epoch = None
        self.station_slots = permit_seconds == 100
        self.repeated_http = self.banner = False
        self.starts = {}

    def recheck(self, op):
        check(self.pos < len(self.events), "missing path recheck")
        start = self.events[self.pos]
        gap = start["ns"] - self.starts[op]
        delay = WLAN_RECHECK if op == "H" else USB_RECHECK
        check(start.get("start") == op and delay//self.ring.scale <= gap < 6*10**9,
              "path recheck outside window")

    def take(self):
        check(self.pos < len(self.events), "truncated trace")
        e = self.events[self.pos]
        if self.pos:
            check(e["ns"] > self.events[self.pos-1]["ns"], "nonmonotonic host time")
        self.pos += 1
        return e

    def transaction(self, op, due):
        start, end = self.take(), self.take()
        check(start.get("start") == op == end.get("end") and start["due"] == due, "operation order")
        limit = self.permit_seconds+1 if op=="A" else 3
        check(end["ns"] - start["ns"] < limit*10**9, "overdue transaction")
        self.starts[op] = start["ns"]
        token = start["token"]
        expected = "B" if op == "U" and self.banner else op
        check(re.fullmatch(f"{expected}/{len(self.ring.rows):08x}/[0-9a-f]{{32}}", token)
              and token[-32:] not in self.used, "wrong cursor or repeated challenge")
        self.used.add(token[-32:])
        raw = base64.b64decode(end["raw"], validate=True)
        maximum = self.protocol.MAX_REPLY if self.protocol else MAX_REPLY
        check(len(raw) <= maximum, "reply too long")
        self.counts[op] += 1
        if op in "AU":
            self.usb_windows.append((start["ns"], end["ns"]))
            self.usb_rx += len(raw)
        if op == "H" and not self.repeated_http:
            skew = (start["ns"]-self.epoch)*self.ring.scale/1e9 - (due+5)
            check(0 <= skew < 10, "missed probe deadline")
        if end["error"] or not raw:
            return None
        if op == "S":
            return True if raw.startswith(b"SSH-2.0-OpenSSH_") and raw.endswith(b"\r\n") else None
        decoder = self.protocol.decode if self.protocol else decode
        reply = decoder(raw, token.encode(), self.key)
        self.ring.accept(op, reply)
        if op == "H" or (op == "U" and self.banner and not self.ring.reset):
            check(due*1000 <= reply[2] < (due+30)*1000 and reply[1] == due//30 + 1,
                  "guest and host clocks disagree")
        return reply

    def exchange(self, op, due):
        self.repeated_http = op == "H" and "H" in self.starts
        return self.transaction(op, due)

    def assess(self, duration, *, historical_prefix=False):
        """Only a retrospective prefix may return an unfinished decision."""
        transient = dict(H=0, S=0, U=0)
        check(self.transaction("A", 0), "missing authentication")
        epoch = self.take()
        self.epoch = epoch["epoch"]
        check(self.events[self.pos-2]["ns"] <= self.epoch <= epoch["ns"], "startup time")
        for due in range(0, duration+1, 60):
            previous_usb_end = self.usb_windows[-1][1]
            pre_probe_ms = self.ring.rows[-1]["elapsed"] if self.ring.rows else None
            probe_ns = self.events[self.pos]["ns"] if self.pos < len(self.events) else None
            self.starts.clear()
            http, ssh, usb, wlan, misses, stop = observe_slot(self, due)
            if any(misses.values()):
                for op, count in misses.items():
                    transient[op] += count
                if not historical_prefix:
                    event = self.take()
                    check(event.get("transient") == misses and event.get("due") == due,
                          "transient count mismatch")
            if stop:
                if http and http[3]:
                    check(self.ring.reset or self.ring.rows and
                          self.ring.rows[-1]["stop"] == http[3], "unmatched stop")
                break
            if historical_prefix and self.pos+1 == len(self.events):
                break
        finish = self.take()
        check(finish.get("finished") == due and self.pos == len(self.events), "missing or extra tail")
        if not historical_prefix:
            check(finish.get("transient", dict(H=0, S=0, U=0)) == transient, "wrong transient totals")
        validate_rows(self.ring.rows)
        if historical_prefix and not stop and due < duration:
            return dict(verdict=None, continue_observation=True, end=due, transient=transient,
                        samples=len(self.ring.rows), counts=self.counts)
        if self.server5:
            check(duration == 21600 and self.station_slots and self.protocol and self.key,
                  "wrong six-hour replay")
        name, hints = verdict(self.ring, http, ssh, usb, wlan, due, duration, server5=self.server5,
                              usb_lost="U" in self.starts and not usb)
        rows = self.ring.rows
        last = rows[-1] if rows else {}
        extra = {}
        if self.server5:
            extra["degraded"] = bool(transient["H"] or transient["S"] or any(
                not r["link"] or not r["lease"] or r["disconnect"] or r["rekey_fail"] or r["dhcp_fail"]
                for r in rows))
        return dict(**extra, verdict=name, hints=hints, end=due, transient=transient, counts=self.counts, samples=len(rows),
                    last_pre_probe_ms=pre_probe_ms,
                    since_previous_usb_ms=round((probe_ns-previous_usb_end)/1e6, 3),
                    usb_rx=self.usb_rx, fallback=self.counts["W"], reset=self.ring.reset,
                    elapsed_s=round((finish["ns"]-self.epoch)/1e9, 3), last_ms=last.get("elapsed"),
                    wraps=len(rows)//32, renew=last.get("renew"), gtk=last.get("gtk"),
                    kicks=last.get("kicks"), boot_ms=last.get("boot"))


def verify(folder):
    launch = json.loads((folder/"launch.json").read_bytes())
    accepted, denied = folder/"result.json", folder/"rejection.json"
    check(accepted.is_file() != denied.is_file(), "missing or ambiguous terminal receipt")
    result = json.loads((denied if denied.is_file() else accepted).read_bytes())
    trace = (folder/"trace.jsonl").read_bytes()
    check(launch["scope"] == "H0_ARM64_VIRT" and launch["device_authority"] is False and
          launch["device_actions"] == 0 and launch["scale"] in (1, 5, 60) and
          0 < launch["duration"] <= HORIZON and len(trace) <= 4 << 20, "wrong study")
    check(hashlib.sha256(trace).hexdigest() == result["trace_sha256"], "trace digest")
    for name, digest in {**launch["sources"], "guest": launch["guest"]}.items():
        check(Path(name).name == name and hashlib.sha256((folder/name).read_bytes()).hexdigest() == digest,
              "producer identity")
    replay = Replay([json.loads(line) for line in trace.splitlines()], launch["scale"])
    try:
        report = replay.assess(launch["duration"])
    except Invalid as error:
        check(denied.is_file() and launch["case"] == "stale" and
              result["rejected"] == str(error) == "time or sequence reversal" and
              replay.pos == len(replay.events) and replay.events[-1]["end"] == "U" and
              replay.ring.seen == 11 and len(replay.ring.rows) == 1, "unexpected rejection")
        return dict(case=launch["case"], verdict=None, rejected=str(error))
    check(accepted.is_file() and launch["case"] != "stale", "inconsistent rejection")
    check(all(report[k] == result[k] for k in ("counts", "reset", "end", "samples")), "live mismatch")
    check(launch["opened"] < replay.events[0]["ns"] and
          abs(report["elapsed_s"]-result["host_elapsed_s"]) < 1, "host duration mismatch")
    console = (folder/"console.log").read_bytes()
    check(b"FAIL " not in console and console.count(b"VM_STATION_READY") == 1,
          "guest startup or re-entry")
    if report["reset"]:
        check(console.count(b"VM_USB_READY") == 2 and b"VM_WATCHDOG_TIMEOUT" in console,
              "no independent VM reset witness")
    elif report["verdict"] in (None, "HEALTHY_12H", "THERMAL_STOP"):
        last = replay.ring.rows[-1]
        witness = f'VM_END {last["seq"]} {last["elapsed"]} {last["boot"]} {last["stop"]}'
        check(witness.encode() in console, "missing completion witness")
    return dict(case=launch["case"], scale=launch["scale"], **report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="+")
    for name in parser.parse_args().run:
        check(re.fullmatch(r"[a-z]+-[a-z0-9_]{8}", name), "invalid private run name")
        print(json.dumps(verify(ROOT/name), sort_keys=True))
