"""Force an early ACK cycle on the isolated ARM64 virtual station only."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_board as board
import station_soak_vm as lab
import probe

original = board.station_script


def fixture(ram, virtual):
    board.require(virtual, "VM only")
    original(ram, virtual)
    script, *attrs = ram["network/station"]
    # Let the guest authorize and publish its first sample. No host
    # namespaces, signal targets or real interfaces participate.
    script += b"""
(
    while read -r up rest </proc/uptime; do
        if [ "${up%.*}" -ge 70 ]; then
            echo "VM renew at $up" >/dev/console
            kill -USR1 "$dhcp"
            exit
        fi
        /network/busybox usleep 250000 || exit 1
    done
) </dev/null >/dev/null 2>&1 7>&- &
"""
    ram["network/station"] = (script, *attrs)


def exercise(self):
    self.wait_until(0, b"VM_USB_READY")
    board.require(self.exchange("A", 0), "permit")
    self.wait_until(0, b"VM_STATION_READY")
    start = probe.clock()
    for due in (0, 60):
        self.wait_until(start+(due+5)*lab.SECOND)
        for op in "HSU":
            board.require(self.exchange(op, due), "incomplete renewal trial")
    rows = self.ring.rows
    board.require([r["renew"] for r in rows]==[0, 1, 1] and not any(r["dhcp_fail"] for r in rows)
                  and rows[1]["lease"] > rows[0]["lease"], "no timely ACK")
    lab.classify.validate_rows(rows)
    # The enclosing harness waits for shutdown and then attempts its
    # standard 5-minute pull replay. Stop here with this distinct schedule.
    folder = self.trace.parent
    console = folder/"console.log"
    end = probe.clock()+10*lab.SECOND
    while b"SOAK return " not in console.read_bytes() and probe.clock()<end:
        lab.time.sleep(.1)
    board.require(b"SOAK stopped reason=0 disarm=0" in console.read_bytes()
                  and b"SOAK return active=1 armed=0" in console.read_bytes(), "return")
    lab.time.sleep(.5)
    receipt = board.publish(folder/"renewal.json", dict(vm=True, device_actions=0, authority=False,
                            test=board.pin(Path(__file__).resolve()), trace=board.pin(self.trace),
                            console=board.pin(console), fixture=board.pin(src/"build-sk02.json"),
                            renew=[r["renew"] for r in rows], remaining=[r["lease"] for r in rows]))
    print("renewal", receipt["sha256"], [r["lease"] for r in rows], flush=True)
    raise Done()


class Done(Exception):
    pass


if __name__=="__main__":
    os.umask(0o077)
    src = board.HOME/sys.argv[1]
    with patch.object(board, "station_script", fixture):
        board.construct(src, True, 60)
    try:
        with patch.object(probe.Probe, "observe", exercise):
            lab.run(src)
    except Done:
        pass
