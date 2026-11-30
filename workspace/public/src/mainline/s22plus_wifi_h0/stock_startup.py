#!/usr/bin/env python3
"""Summarize observed BCM4389 startup events in one retained Samsung bugreport section."""

import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile


HEADERS = {
    "previous": b"------ LAST KMSG (/proc/last_kmsg) ------",
    "current": b"------ KERNEL AP_KLOG (/proc/ap_klog) ------",
}
STAMP = re.compile(rb"^\[\s*(\d+)\.(\d{6})\]")
SHARED = re.compile(rb"dhdpcie_readshared: addr=(0x[0-9a-fA-F]+) nvram_csm=(0x[0-9a-fA-F]+)")
RING = re.compile(rb"dhd_send_d2h_ringcreate ringid: (\d+) idx: \d+ max_h2d: \d+")
EDL_DESCRIPTOR = re.compile(
    rb"max items=(\d{1,5}); len_item=(\d{1,5}); ring_id=(\d{1,5}); "
    rb"low_addr=0x([0-9a-fA-F]{1,8}); high_addr=0x([0-9a-fA-F]{1,8})"
)
RESPONSE = re.compile(
    rb"dhd_prot_process_d2h_ring_create_complete ring create Response status = (-?\d+) "
    rb"ring (\d+), id (0x[0-9a-fA-F]+)"
)


def summarize(lines, section):
    active = False
    attempt = None
    attempts = []
    requested_ring = None
    pending_edl = None
    expect_descriptor = False
    descriptor = None
    for line in lines:
        if expect_descriptor:
            expect_descriptor = False
            match = EDL_DESCRIPTOR.fullmatch(line.strip())
            if match and int(match[3]) == pending_edl[0]:
                items, item_bytes = int(match[1]), int(match[2])
                if 0 < items <= 0xffff and 0 < item_bytes <= 0xffff:
                    base = (int(match[5], 16) << 32) | int(match[4], 16)
                    # The selected FYG8 DT declares this 256 MiB IOVA pool.
                    descriptor = {
                        "items": items, "item_bytes": item_bytes,
                        "in_stock_iova_pool": 0xa0000000 <= base
                        and base + items * item_bytes <= 0xb0000000,
                    }
        if line.startswith(b"------ "):
            active = line.rstrip() == HEADERS[section]
            attempt = None
            continue
        if not active:
            continue
        stamp = STAMP.match(line)
        if not stamp:
            continue
        time_us = int(stamp[1]) * 1_000_000 + int(stamp[2])
        if b"dhdpcie_bus_download_state: Took ARM out of Reset" in line:
            attempt = {"release_uptime_us": time_us}
            attempts.append(attempt)
            requested_ring = pending_edl = None
            continue
        if attempt is None:
            continue
        elapsed = time_us - attempt["release_uptime_us"]
        if elapsed < 0:
            attempt = None
            continue
        if match := SHARED.search(line):
            if int(match[1], 16) != int(match[2], 16):
                attempt.setdefault("changed_shared_word_us", elapsed)
        elif b"dhd_prot_d2h_sync_init(): D2H sync mechanism is SEQNUM" in line:
            attempt.setdefault("seqnum_selected_us", elapsed)
        elif match := RING.search(line):
            requested_ring = int(match[1])
            pending_edl = None
        elif b"dhd_send_d2h_ringcreate: sending d2h EDL ring create:" in line:
            descriptor = None
            if requested_ring is not None:
                pending_edl = (requested_ring, elapsed)
                requested_ring = None
                expect_descriptor = True
        elif match := RESPONSE.search(line):
            # Broadcom assigns 0xfffc to this debug ring request. Other
            # completion types can be interleaved in the same boot log.
            if (pending_edl is not None and int(match[2]) == pending_edl[0]
                    and int(match[3], 16) == 0xFFFC):
                if int(match[1]) == 0 and elapsed >= pending_edl[1] and "edl_reply_us" not in attempt:
                    attempt["edl_request_us"] = pending_edl[1]
                    attempt["edl_reply_us"] = elapsed
                    attempt["edl_round_trip_us"] = elapsed - pending_edl[1]
                    if descriptor is not None:
                        attempt["edl_descriptor"] = descriptor
                pending_edl = None
        elif b"dhd_sync_with_dongle: GET_REVINFO device 0x4441, vendor 0x14e4, chipnum 0x4389" in line:
            attempt.setdefault("chip_revision_reply_us", elapsed)
        elif b"dhd_apply_default_clm: CLM download succeeded" in line:
            attempt.setdefault("clm_success_us", elapsed)
    return attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("section", choices=HEADERS)
    args = parser.parse_args()
    with ZipFile(args.archive) as archive, archive.open("dumpstate.txt") as lines:
        print(json.dumps(summarize(lines, args.section), indent=2))


if __name__ == "__main__":
    main()
