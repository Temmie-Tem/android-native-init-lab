"""Catch short timer jobs between the longer whole-VM samples."""
import json
from pathlib import Path
import time
from sample import service

stop = time.monotonic() + 2400
with Path("/run/jobs.jsonl").open("x") as out:
    while time.monotonic() < stop and not Path("/run/stop-jobs").exists():
        for name in ("hd-archive", "hd-summary", "hd-daily", "hd-rotate"):
            values = service(name)
            if values and values["pids"]:
                print(json.dumps([time.time(), name, values]), file=out, flush=True)
        time.sleep(.25)
