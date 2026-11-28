"""Read per-slot direction evidence without ordering fixed windows across boots."""
import argparse
import json
from pathlib import Path
import struct

from tlmm_gpio_h0 import decode as gpio_slots, digest, frames

TILES = ("west", "south", "north")
# Last GPIO in each tile run in sm8250_groups[]. Verification independently
# compares the complete traversal to the packaged DT, source and ARM64 loads.
TILE_RUNS = ((3, "south"), (23, "north"), (27, "south"), (31, "north"),
             (65, "south"), (68, "north"), (76, "south"), (84, "north"),
             (91, "south"), (124, "north"), (132, "south"), (179, "west"), (180, "south"))
READ_ORDER = tuple(pin for pin in range(181) if not 40 <= pin <= 43)


def decode(window, nonce):
    # The new build has its own nonce. PID1 and pre-loop worker snapshots keep
    # the GPIO schema, including its anchor, epoch and independent slot checks.
    milestones = gpio_slots(window, nonce)
    key = digest(window[24:40], bytes.fromhex(nonce))
    directions = []
    for index in range(2):
        slot = window[160 + index * 40:200 + index * 40]
        if slot[:4] != b"TLD3" or digest(slot[:24], key) != slot[24:]:
            continue
        seq, entered, returned, tile, reg = struct.unpack("<5I", slot[4:24])
        if not 1 <= seq <= 2 * len(READ_ORDER) or (seq - 1) % 2 != index:
            raise ValueError("invalid direction sequence or slot")
        position = (seq - 1) // 2
        pin = READ_ORDER[position]
        last_return = pin if seq % 2 == 0 else (READ_ORDER[position-1] if position else -1)
        expected_tile = next(name for end, name in TILE_RUNS if pin <= end)
        if (entered != pin + 1 or returned != last_return + 1 or tile >= len(TILES)
                or TILES[tile] != expected_tile or reg != (0xb8000 if pin == 180 else pin * 0x1000)):
            raise ValueError("direction slot differs from the qualified y2q traversal")
        directions.append(dict(sequence=seq, before_gpio=entered-1,
                               returned_gpio=returned-1 if returned else None,
                               tile=TILES[tile], ctl_offset=reg))
    return dict(directions=directions, milestones=milestones)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", type=Path)
    parser.add_argument("nonce")
    args = parser.parse_args()
    if not args.window.is_file():
        parser.error("expected a saved window")
    with args.window.open("rb") as f:
        print(json.dumps(decode(f.read(241), args.nonce), indent=2))
