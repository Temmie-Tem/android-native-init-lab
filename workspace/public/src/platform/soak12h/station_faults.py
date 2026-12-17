"""Additional negative controls. Only disposable ARM64 station VMs."""
import json
import os
from pathlib import Path
import re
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
        if case=="guardian":
            # Bypass the cooperative 'returning' flag to exercise the actual
            # pidfd after the one-shot channel is gone. PID 1 witnesses two
            # missed kick periods, then the harness reaps the disposable VM.
            guard=(HERE/"board_guard.inc").read_text()
            key="        if (active) {"
            (folder/"board_guard.inc").write_text(only(guard, key, key+r"""
#ifndef STATION_VM
#error VM injection
#endif
            if (life->epoch && t>=life->epoch+7000 && guard_channel==-1) {
                dprintf(2,"INJECT guardian ping=%llu\n",(unsigned long long)life->last_ping);
                _exit(73);
            }"""))
            init=folder/"init.c"
            key="        pid_t p=waitpid(child_pid,&status,WNOHANG);"
            init.write_text(only(init.read_text(), key, r"""
        if (life->epoch && now_ms()>=life->epoch+19000) {
            dprintf(2,"VM lost guardian armed=%d ping=%llu\n",life->armed,
                    (unsigned long long)life->last_ping);
            park(92);
        }
""" + key))
            return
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
    sensor = case in INJECTIONS or case=="guardian"
    require(sensor or case in ("wifi", "both", "usb", "transient"), "unknown negative control")
    src = sensor_image(case, name) if sensor else HOME/name
    require(src.resolve()==src and src.parent==HOME, "VM folder")
    info = read(src/"build-sk02.json")
    duration=300 if sensor or case=="transient" else 1800
    require(info["vm"] and info["duration"]==duration, "wrong fixture")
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
                if case=="usb" and not slot and self.counts["U"] >= 2:
                    raise OSError("virtual USB unavailable")
                if case=="transient" and ((slot==1 and self.counts["H"] in (2,5,6)) or
                                          (slot==2 and self.counts["S"]==3)):
                    raise TimeoutError()
                if case in ("wifi","both") and self.counts["H"] >= 2 and (case=="both" or slot):
                    raise OSError("virtual link unavailable")
                connect(stream, slot)
            self.connect = dropped
            if case=="transient":
                # Lose the first final U response after the guest sent it.
                receive=probe.socket.socket.recv
                exchange=self.exchange
                def lose_response(stream, *args):
                    receive(stream,*args)
                    raise TimeoutError()
                def exercise_final(op,due):
                    if op=="U" and due==duration and self.counts["U"]==2:
                        with patch.object(probe.socket.socket,"recv",lose_response):
                            return exchange(op,due)
                    return exchange(op,due)
                self.exchange=exercise_final
            result = original(self)
            events = [json.loads(line) for line in self.trace.read_bytes().splitlines()]
            report = classify.Replay(events, 1, key=self.key, permit_seconds=100).assess(duration)
            verdict={"both":"BOTH_LOST","wifi":"WIFI_LOSS_USB_ALIVE",
                     "usb":"USB_LOSS_WIFI_ALIVE","transient":None}[case]
            require(result["end"]==(300 if case in ("usb","transient") else 60)
                    and report["verdict"]==verdict, "path classification")
            if case=="transient":
                require(report["transient"]==result["transient"]==dict(H=3,S=1,U=1)
                        and report["samples"]==11 and report["counts"]["U"]==4, "transient retry")
        # The guard writes its final state immediately before the VM shutdown.
        console = folder/"console.log"
        end = probe.clock() + (20 if sensor else 46)*lab.SECOND
        witness=b"VM lost guardian " if case=="guardian" else b"SOAK return "
        while witness not in console.read_bytes() and probe.clock()<end:
            time.sleep(.1)
        lines = console.read_bytes()
        require(lines.count(b"SOAK long ")==1, "missing promotion")
        if case!="guardian":
            require(b"SOAK return active=1" in lines, "missing return")
        if sensor:
            require(b"INJECT "+case.encode() in lines, "missing injection")
        if case=="guardian":
            before=re.search(rb"INJECT guardian ping=([0-9]+)",lines)
            after=re.search(rb"VM lost guardian armed=1 ping=([0-9]+)",lines)
            require(before and after and before[1]==after[1] and int(before[1])>0 and
                    b"G0Q_RAM_PARK error=71" in lines[before.end():after.start()] and
                    b"SOAK stopped" not in lines, "fed or disarmed after guardian loss")
        elif case=="transient":
            require(b"SOAK stopped reason=0 disarm=0" in lines and
                    b"SOAK return active=1 armed=0" in lines, "transient caused stop")
        elif case=="freeze":
            require(b"active=1 armed=1" in lines, "no independent stop")
        else:
            require(b"G0Q_RAM_PARK error=72" in lines and b"SOAK stopped" not in lines
                    and b"SOAK return active=1 armed=1" in lines,
                    "stop did not retain the armed descriptor through guardian return")
        # Let QEMU finish. The enclosing harness always reaps this process.
        time.sleep(.5)
        result = dict(vm=True, authority=False, device_actions=0, case=case, report=report,
                      trace=pin(self.trace), console=pin(console), fixture=pin(src/"build-sk02.json"),
                      test=pin(Path(__file__).resolve()), harness=pin(Path(lab.__file__).resolve()))
        if case=="guardian":
            result["injection"]=[pin(src/name) for name in ("init.c","board_guard.inc")]
        elif sensor:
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
