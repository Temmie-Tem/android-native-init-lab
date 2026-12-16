"""Additional negative controls. Only disposable ARM64 station VMs."""
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_board as board
from build_board import HERE, HOME, only, pin, publish, require, sha, read
import station_soak_vm as lab
import probe
import classify

INJECTIONS = {
    "battery": "life->battery=45000;",
    "cpu": "zones[0]=70000;",
    "expired": 'if (close(creat("/run/lease.stop",0600))) _exit(91);',
    "freeze": "for (;;) pause();",
}


def sensor_image(case, name):
    src = HOME/name
    render = board.render

    def inject(folder, virtual):
        require(virtual and folder==src, "VM only")
        render(folder, virtual)
        key = "int soc=life->soc, current=life->current;"
        block = """
#ifndef STATION_VM
#error test fixture outside VM
#endif
        if (start && now>=start+7000) {
            dprintf(2,"INJECT %s\\n");
            %s
        }
        """ % (case, INJECTIONS[case])
        (folder/"board_live.inc").write_text(only((HERE/"board_live.inc").read_text(), key, block+key))
    with patch.object(board, "render", inject):
        board.construct(src, True, 300)
    return src


class Completed(Exception):
    pass


def run(case, name):
    # Loss controls boot the same unmodified real-time VM as the positive.
    sensor = case in INJECTIONS
    require(sensor or case in ("wifi", "both"), "unknown negative control")
    src = sensor_image(case, name) if sensor else HOME/name
    require(src.resolve()==src and src.parent==HOME, "VM folder")
    info = read(src/"build-sk02.json")
    require(info["vm"] and info["duration"]==(300 if sensor else 1800), "wrong fixture")
    original = probe.Probe.observe

    def exercise(self):
        folder = self.trace.parent
        if sensor:
            self.wait_until(0, b"VM_USB_READY")
            require(self.exchange("A", 0), "one permit")
            self.wait_until(0, b"VM_STATION_READY")
            start = probe.clock()
            self.wait_until(start+5*lab.SECOND)
            for op in "HSU":
                require(self.exchange(op, 0), "unhealthy control before injection")
            report = None
        else:
            connect = self.connect
            def dropped(stream, slot):
                if self.counts["H"] >= 2 and (case=="both" or slot):
                    raise OSError("virtual link unavailable")
                connect(stream, slot)
            self.connect = dropped
            result = original(self)
            events = [json.loads(line) for line in self.trace.read_bytes().splitlines()]
            report = classify.Replay(events, 1, key=self.key, permit_seconds=100).assess(1800)
            require(result["end"]==60 and report["verdict"]==
                    ("BOTH_LOST" if case=="both" else "WIFI_LOSS_USB_ALIVE"), "path classification")
        # The guard writes its final state immediately before the VM shutdown.
        console = folder/"console.log"
        end = probe.clock() + (20 if sensor else 46)*lab.SECOND
        while b"SOAK return " not in console.read_bytes() and probe.clock()<end:
            time.sleep(.1)
        lines = console.read_bytes()
        require(lines.count(b"SOAK long ")==1 and b"SOAK return active=1" in lines, "missing return")
        if sensor:
            require(b"INJECT "+case.encode() in lines, "missing injection")
        if case=="freeze":
            require(b"active=1 armed=1" in lines, "no independent stop")
        else:
            require(b"SOAK stopped reason=70 disarm=0" in lines and b"active=1 armed=0" in lines,
                    "missing disarm")
        # Let QEMU finish. The enclosing harness always reaps this process.
        time.sleep(.5)
        result = dict(vm=True, authority=False, device_actions=0, case=case, report=report,
                      trace=pin(self.trace), console=pin(console), fixture=pin(src/"build-sk02.json"),
                      test=pin(Path(__file__).resolve()), harness=pin(Path(lab.__file__).resolve()))
        if sensor:
            result["injection"] = pin(src/"board_live.inc")
        print(case, folder.name, publish(folder/"fault.json", result)["sha256"], flush=True)
        raise Completed()

    try:
        with patch.object(probe.Probe, "observe", exercise):
            lab.run(src)
    except Completed:
        return
    raise AssertionError("lost injection")


if __name__=="__main__":
    os.umask(0o077)
    run(*sys.argv[1:])
