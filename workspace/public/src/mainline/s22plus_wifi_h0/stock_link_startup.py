#!/usr/bin/env python3
"""Measure complete FYG8 RC0 and WLAN startup sequences in retained kernel logs."""

import argparse
from collections import deque
import json
from pathlib import Path
import re
from statistics import median
from zipfile import ZipFile

from stock_startup import STAMP

# Labels describe prints, not electrical samples or register writes.
MARKERS = {
    b"Initial WL_REG_ON: [1]": "initial_high",
    b"Call msm_pcie_enumerate": "enumerate",
    b"Release the reset of endpoint of RC0.": "reset_release",
    b"PCIe RC0 link initialized": "link",
    b"PCIe RC0 Current GEN2, 1 lanes": "gen2_x1",
    b"PCIe RC0: PARF LTSSM_STATE: LTSSM_L2_IDLE": "l2",
    b"dhd_wlan_power Enter: power off": "power_off",
    b"dhd_wlan_power Enter: power on": "power_on",
    b"WL_REG_ON on-step-2 : [1]": "high",
    b"dhd_net_bus_devreset Disable L1ss EP side": "disable_print",
    b"******** Perform FLR ********": "flr_start",
    b"******** FLR Succedeed ********": "flr_done",
    b"dhdpcie_bus_download_state: Took ARM out of Reset": "firmware_release",
    b"Firmware version = wl0:": "firmware_banner",
    b"dhd_bus_start: Enable L1ss EP side": "enable_print",
}
EVENT = re.compile(b"|".join(re.escape(marker) for marker in MARKERS))
COLOR = re.compile(rb"\x1b\[[0-9;]*m")
INITIAL = ("initial_high", "enumerate", "reset_release", "link", "gen2_x1", "l2", "power_off")
RADIO = ("power_on", "high", "disable_print", "reset_release", "link", "gen2_x1",
         "flr_start", "flr_done", "firmware_release", "firmware_banner", "enable_print")
PATTERNS = {"initial": INITIAL, "radio": RADIO, "both": INITIAL + RADIO}


def collect(lines):
    found = {name: set() for name in PATTERNS}
    recent = deque(maxlen=len(PATTERNS["both"]))
    previous = None
    for line in lines:
        if b"\x1b" in line:
            line = COLOR.sub(b"", line)
        if line.startswith(b"------ "):
            recent.clear()
            previous = None
            continue
        stamp = STAMP.match(line)
        if not stamp:
            continue
        now = int(stamp[1]) * 1_000_000 + int(stamp[2])
        if previous is not None and now < previous:
            recent.clear()
        previous = now
        event = EVENT.search(line, stamp.end())
        if not event:
            continue
        recent.append((MARKERS[event[0]], now))
        for name, pattern in PATTERNS.items():
            if recent[-1][0] != pattern[-1] or len(recent) < len(pattern):
                continue
            tail = list(recent)[-len(pattern):]
            times = tuple(t for _, t in tail)
            if tuple(k for k, _ in tail) == pattern and all(a < b for a, b in zip(times, times[1:])):
                found[name].add(times)
    return found


def summarize(groups):
    joined = {name: set() for name in PATTERNS}
    for group in groups:
        for name, sequences in group.items():
            joined[name].update(sequences)

    def interval(name, start, end):
        pattern = PATTERNS[name]
        first, last = pattern.index(start), pattern.index(end)
        values = [seq[last] - seq[first] for seq in joined[name]]
        if values:
            return {"min_us": min(values), "median_us": median(values), "max_us": max(values)}
        return None

    return {
        "distinct_sequences": {name: len(seqs) for name, seqs in joined.items()},
        "initial_high_to_reset_release": interval("initial", "initial_high", "reset_release"),
        "initial_reset_release_to_link": interval("initial", "reset_release", "link"),
        "radio_high_to_reset_release": interval("radio", "high", "reset_release"),
        "radio_reset_release_to_link": interval("radio", "reset_release", "link"),
        "radio_link_to_flr": interval("radio", "link", "flr_start"),
        "radio_flr_duration": interval("radio", "flr_start", "flr_done"),
        "firmware_release_to_banner": interval("radio", "firmware_release", "firmware_banner"),
        "between_link_startups_power_off_to_on": interval("both", "power_off", "power_on"),
    }


def read_capture(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive, archive.open("dumpstate.txt") as lines:
            return collect(lines)
    with path.open("rb") as lines:
        return collect(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path, nargs="+")
    print(json.dumps(summarize(read_capture(p) for p in parser.parse_args().captures), indent=2))
