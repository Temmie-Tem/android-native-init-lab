"""GPIO milestone format for the S20+ upstream reservation experiment."""
from pathlib import Path
from build_consolidated import local_adapter

EXTRA = ("gpio19_returned", "gpio24_before_after19", "gpio24_returned_after19")
source = Path(__file__).with_name("tlmm_gpio_h0.py")
gpio = local_adapter(source, "9a4a8a2759f17c1150b66cd13ef95156cfc54f0b8e23522eb5261be195ef18a9",
                     [(' "gpio_error", "drvdata_set")', ' "gpio_error", "drvdata_set") + EXTRA')], {"EXTRA": EXTRA})
frames, EVENTS, FLUSH, outcomes = gpio.frames, gpio.EVENTS, gpio.FLUSH, gpio.outcomes
BARRIER_PATH, IDLE_PATH = gpio.BARRIER_PATH, gpio.IDLE_PATH


def decode(window, nonce):
    rows = gpio.decode(window, nonce)
    for row in rows:
        seen = set(row["worker"])
        if (set(row["initial"]).intersection(EXTRA)
                or (EXTRA[1] in seen and EXTRA[0] not in seen)
                or (EXTRA[2] in seen and EXTRA[1] not in seen)):
            raise ValueError("impossible reserved GPIO boundary")
    return rows
