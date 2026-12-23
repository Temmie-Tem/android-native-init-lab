"""Read a private delivery with a private, byte-checked copy of the live lean reader."""
from pathlib import Path
import os
import sys

# Start in a fresh interpreter so earlier build imports cannot shadow the reader.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"resident_ram"))
import delivery
from delivery import LAB, pin, publish, read, require, sha, verify


def check():
    home = LAB/"workspace/private/outputs/s22plus-early-wdt-h0-20261223"
    if os.environ.get("BV2_ARMED_FINISH")=="1":
        home = home.with_name("s22plus-armed-finish-h0-20261223")
    delivery.WORK, delivery.LEAN = home, home/"lean"
    lean, peer = delivery.reader()
    folder = home/"delivery"
    station = pin(folder/"delivery.json")
    value = read(verify(station))
    require(value["duration"]==1800 and value["authority"] is False and value["device_actions"]==0,
            "wrong trial")
    fields = dict(station=station, ap=value["ap"], boot_sha256=value["boot"]["sha256"],
                  acm_serial=value["network"]["serial"], return_seconds=1800+peer.RETURN_MARGIN)
    lean.private_path(LAB,Path(value["ap"]["path"]))
    member = delivery.check(fields)
    for item in [value["boot"],*value["runtime_sources"].values()]:
        verify(item,maximum=128<<20)
    readers={p.name:sha(p) for p in delivery.LEAN.glob("*.py")}
    require(all(sha(delivery.MAIN/"workspace/public/src/scripts/revalidation"/n)==h
                for n,h in readers.items()), "live reader changed")
    publish(folder/"station-fields.json",fields)
    publish(home/"accept.json",dict(member=member, station=station, readers=readers,
            replay="retained LAN captures",preflight=True, device_actions=0,authority=False))
    print("PASS lean BOOT, BV21 Station, replayed LAN, 3 refusals", member, fields["return_seconds"])


if __name__=="__main__":
    os.umask(0o077)
    check()
