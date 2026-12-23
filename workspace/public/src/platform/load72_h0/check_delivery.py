"""Exercise a private copy of lean through the last offline delivery check."""
from pathlib import Path
import os
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[5]
HOME = ROOT/"workspace/private/outputs"/os.environ.get("LOAD72_HOME", "bv2-load72")
SRC = ROOT/"workspace/public/src"
COPY = HOME/sys.argv[1] if __name__=="__main__" else HOME/"lean"
sys.path[:0] = list(map(str, (COPY, SRC/"scripts/revalidation", SRC, SRC/"scripts/host_tools")))
import s22plus_lean as runner
import s22plus_lean_station as adapter
import s22plus_bv2_layout_v1 as layout
from s22plus_native_records_v3 import pin, verify, require, read


class MeasurementBoundary(Exception):
    pass


def check(mode):
    require(COPY.parent == HOME and COPY.resolve() == COPY and
            all(Path(m.__file__).parent == COPY for m in (runner, adapter, adapter.station)),
            "use copied lean sources only")
    ref = pin(HOME/("delivery-"+mode)/"delivery.json")
    value = read(verify(ref))
    task = dict(station=ref, ap=value["ap"], boot_sha256=value["boot"]["sha256"],
                acm_serial=value["network"]["serial"], return_seconds=value["return_seconds"])
    with runner._pin(value["ap"],"H0 candidate") as image:
        member = runner._check_boot(image,task["boot_sha256"])
    require(member == value["member"] and value["return_seconds"] <= 72*3600+3300 and
            value["boot"] == pin(verify(value["boot"], maximum=layout.LIMIT), maximum=layout.LIMIT),
            "package mismatch")
    # No grant, run(), D0, interface observation or operator session. Interrupt
    # at the first measurement call, after real TLS and LAN identity validation.
    with patch.object(adapter.Station, "measure", side_effect=MeasurementBoundary) as boundary:
        try:
            adapter.Station(ROOT,task,HOME)
        except MeasurementBoundary:
            boundary.assert_called_once()
        else:
            raise AssertionError("missing offline boundary")
        for bad in (dict(return_seconds=value["duration"]), dict(boot_sha256="0"*64),
                    dict(ap=dict(task["ap"],size=1))):
            try:
                adapter.Station(ROOT,dict(task,**bad),HOME)
            except ValueError as e:
                require("wrong BV21 delivery or duration" in str(e), "unexpected failure")
            else:
                raise AssertionError("invalid delivery admitted")
    result = layout.final_ap(value)
    vm = HOME/("vm-"+mode)
    layout.match_vm(result,(vm/"init.cpio.gz").read_bytes(),read(vm/"build.json")["archive"])
    print(value["study"],value["duration"],task["return_seconds"],result["members"],"offline OK")


if __name__ == "__main__":
    check(sys.argv[2])
