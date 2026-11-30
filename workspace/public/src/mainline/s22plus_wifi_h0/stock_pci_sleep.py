#!/usr/bin/env python3
"""Summarize complete FYG8 Wi-Fi runtime-PM cycles in a retained kernel log or bugreport."""

import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile, is_zipfile

from stock_startup import STAMP


STAGES = (
    b"dhd_bus_handle_d3_ack: D3_ACK Recieved",
    b"BEFORE_EP_SUSPEND:",
    b"AFTER_EP_SUSPEND:",
    b"msm_pcie_pm_suspend: PCIe RC0: PARF LTSSM_STATE: LTSSM_L2_IDLE",
    b"msm_pcie_disable: PCIe: Assert the reset of endpoint of RC0",
    b"msm_pcie_enable: PCIe: Release the reset of endpoint of RC0",
    b"msm_pcie_link_train: PCIe RC0 link initialized",
    b"AFTER_EP_RESUME:",
    b"runtime resume ended",
)
TASK_PREFIX = re.compile(rb"^[A-Z]?\s*\[[^\]]+\]\s*")
WAKE_HEADER = b"PM: Active wake lock:"
WAKE_ROW = re.compile(rb"PM: ([\w.-]+): active_count\((\d+)\), active_time\((\d+)\), total_time\(\d+\)")
USB_SOURCES = {b"usb_notify", b"a600000.ssusb"}


def collect(lines):
    """Return marker times and wake-group times; never join across a section or clock reset."""
    cycles = {}
    stages = []
    samples = []
    sources = set()
    group_start = None
    previous = None

    for line in lines:
        if line.startswith(b"------ "):
            stages.clear()
            samples.clear()
            group_start = None
            previous = None
            continue
        match = STAMP.match(line)
        if not match:
            continue
        now = int(match[1]) * 1_000_000 + int(match[2])
        if previous is not None and now < previous:
            stages.clear()
            samples.clear()
            group_start = None
        previous = now

        message = TASK_PREFIX.sub(b"", line[match.end():], count=1).strip()

        # Only count a complete active-wake printout while RC0 reset is asserted.
        if len(stages) == 5 and group_start is not None:
            row = WAKE_ROW.fullmatch(message)
            if row and now - group_start <= 100_000:
                if row[1] in USB_SOURCES and int(row[2]) > 0 and int(row[3]) > 0:
                    sources.add(row[1])
                if sources == USB_SOURCES:
                    samples.append((group_start, now))
                    group_start = None
                continue
            group_start = None
        if len(stages) == 5 and message == WAKE_HEADER:
            group_start = now
            sources.clear()
            continue

        for number, marker in enumerate(STAGES):
            if marker not in line:
                continue
            if number == len(STAGES) - 1 and b"dhd_runtimepm_state" not in line:
                continue
            group_start = None
            if number == 0:
                stages = [now]
                samples.clear()
            elif number == len(stages) and stages[-1] < now:
                stages.append(now)
                if len(stages) == len(STAGES):
                    starts = (start for start, end in samples if stages[4] < start and end < stages[5])
                    cycles.setdefault(tuple(stages), set()).update(starts)
                    stages.clear()
                    samples.clear()
            else:
                stages.clear()
                samples.clear()
            break
    return cycles


def summarize(cycles):
    return {
        "runtime_pm_cycles": len(cycles),
        "cycles_with_both_usb_sources_active_during_reset": sum(bool(times) for times in cycles.values()),
        "distinct_active_wake_samples_in_reset": len({t for times in cycles.values() for t in times}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    path = parser.parse_args().capture
    if is_zipfile(path):
        with ZipFile(path) as archive, archive.open("dumpstate.txt") as lines:
            result = collect(lines)
    else:
        with path.open("rb") as lines:
            result = collect(lines)
    print(json.dumps(summarize(result), indent=2))


if __name__ == "__main__":
    main()
